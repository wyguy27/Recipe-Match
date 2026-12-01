from django.db.models import Count, F, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from .models import Cuisine, Ingredient, Recipe

POPULAR_RECIPE_COUNT = 9
POPULAR_CUISINE_COUNT = 4
CUISINE_RECIPE_COUNT = 9
SEARCH_RESULT_COUNT = 30
FRIDGE_CHIP_COUNT = 24

# Left out of the fridge chips: almost every recipe uses these, or they're too vague
PANTRY_STAPLES = [
    "water", "salt", "pepper", "salt and pepper", "cooking oil", "olive oil",
    "vegetable", "stock", "meat", "seasoning", "juice", "spices", "wrap",
    "all purpose flour", "sugar", "vinegar",
]

# Checkbox name on the search form -> Diet.name values stored in the database
DIET_FILTERS = {
    "gluten": ["gluten free"],
    "keto": ["ketogenic"],
    "vegetarian": ["vegetarian", "lacto ovo vegetarian"],
    "vegan": ["vegan"],
    "pescetarian": ["pescetarian", "pescatarian"],
}


def popular_recipes(queryset=None):
    """Recipes ordered by visits, with id as a stable tie-breaker."""
    if queryset is None:
        queryset = Recipe.objects.all()
    return queryset.order_by("-visited_count", "id")


def index(request):
    popular_foods = popular_recipes()[ : POPULAR_RECIPE_COUNT]
    popular_cuisines = (
        Cuisine.objects
        .annotate(total_visits=Sum("recipes__visited_count"), recipe_count=Count("recipes"))
        .filter(recipe_count__gt=0)
        .order_by("-total_visits", "-recipe_count", "name")[ : POPULAR_CUISINE_COUNT]
    )
    return render(request, "recipes/homepage.html", {
        "popular_foods" : popular_foods,
        "popular_cuisines" : popular_cuisines,
    })


def cuisine(request, cuisine_id):
    cuisine = get_object_or_404(Cuisine, pk=cuisine_id)
    recipes = popular_recipes(cuisine.recipes.all())[ : CUISINE_RECIPE_COUNT]
    return render(request, "recipes/cuisine.html", {
        "cuisine" : cuisine.name,
        "recipes" : recipes,
    })


def recipe(request, recipe_id):
    recipe_obj = get_object_or_404(Recipe, pk=recipe_id)
    Recipe.objects.filter(pk=recipe_obj.pk).update(visited_count=F("visited_count") + 1)

    return render(request, "recipes/recipe.html", {
        "recipe": recipe_obj,
        "recipe_ingredients": recipe_obj.ingredients.select_related("ingredient"),
    })


def fridge_ingredients():
    """The most-used ingredients, minus pantry staples, for the clickable chips."""
    return (
        Ingredient.objects
        .exclude(name__in=PANTRY_STAPLES)
        .annotate(recipe_count=Count("recipe_ingredients"))
        .order_by("-recipe_count", "name")[ : FRIDGE_CHIP_COUNT]
    )


def search_form_context(query="", cuisine_id="", checked_diets=(), checked_ingredients=(), more_ingredients=""):
    """Everything _search_form.html needs to draw the form."""
    return {
        "cuisines": Cuisine.objects.filter(recipes__isnull=False).distinct().order_by("name"),
        "diet_options": [(key, names[0].title()) for key, names in DIET_FILTERS.items()],
        "fridge_ingredients": fridge_ingredients(),
        "query": query,
        "selected_cuisine": cuisine_id,
        "checked_diets": checked_diets,
        "checked_ingredients": checked_ingredients,
        "more_ingredients": more_ingredients,
    }


def search(request):
    return render(request, "recipes/search.html", search_form_context())


def results(request):
    query = request.GET.get("search", "").strip()
    cuisine_id = request.GET.get("cuisine", "").strip()
    checked_diets = [key for key in DIET_FILTERS if request.GET.get(key)]
    checked_ingredients = [int(i) for i in request.GET.getlist("ingredient") if i.isdigit()]
    more_ingredients = request.GET.get("more_ingredients", "").strip()
    typed_terms = [term.strip() for term in more_ingredients.split(",") if term.strip()]

    recipes = Recipe.objects.all()
    if query:
        recipes = recipes.filter(name__icontains=query)
    if cuisine_id.isdigit():
        recipes = recipes.filter(cuisines=cuisine_id)
    for key in checked_diets:
        recipes = recipes.filter(diets__name__in=DIET_FILTERS[key])

    # "What's in your fridge": the clicked chips plus anything typed in
    # (typed names match partially, so "chicken" also finds "chicken breast").
    ingredient_ids = set(checked_ingredients)
    for term in typed_terms:
        ingredient_ids.update(Ingredient.objects.filter(name__icontains=term).values_list("id", flat=True))

    if checked_ingredients or typed_terms:
        # Keep recipes that use at least one of the ingredients, and show
        # the ones that use the most of them first.
        recipes = (
            recipes
            .filter(ingredients__ingredient__in=ingredient_ids)
            .annotate(matched=Count("ingredients__ingredient", distinct=True))
            .order_by("-matched", "-visited_count", "id")
        )
    else:
        recipes = popular_recipes(recipes.distinct())
    recipes = recipes[ : SEARCH_RESULT_COUNT]

    cuisine_name = Cuisine.objects.filter(pk=cuisine_id).values_list("name", flat=True).first() if cuisine_id.isdigit() else None
    chip_names = list(Ingredient.objects.filter(id__in=checked_ingredients).values_list("name", flat=True))
    filters = ([cuisine_name] if cuisine_name else []) + [
        DIET_FILTERS[key][0].title() for key in checked_diets
    ] + chip_names + typed_terms

    context = search_form_context(query, cuisine_id, checked_diets, checked_ingredients, more_ingredients)
    context.update({"recipes": recipes, "filters": filters})
    return render(request, "recipes/results.html", context)


def about(request):
    return HttpResponse("You are at the about us page.")
