from django.db.models import Count, F, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from .models import Cuisine, Recipe

POPULAR_RECIPE_COUNT = 9
POPULAR_CUISINE_COUNT = 4
CUISINE_RECIPE_COUNT = 9
SEARCH_RESULT_COUNT = 30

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


def search(request):
    cuisines = Cuisine.objects.filter(recipes__isnull=False).distinct().order_by("name")
    return render(request, "recipes/search.html", {"cuisines": cuisines})


def results(request):
    query = request.GET.get("search", "").strip()
    cuisine_id = request.GET.get("cuisine", "").strip()
    checked_diets = [key for key in DIET_FILTERS if request.GET.get(key)]

    recipes = Recipe.objects.all()
    if query:
        recipes = recipes.filter(name__icontains=query)
    if cuisine_id.isdigit():
        recipes = recipes.filter(cuisines=cuisine_id)
    for key in checked_diets:
        recipes = recipes.filter(diets__name__in=DIET_FILTERS[key])

    recipes = popular_recipes(recipes.distinct())[ : SEARCH_RESULT_COUNT]

    cuisine_name = Cuisine.objects.filter(pk=cuisine_id).values_list("name", flat=True).first() if cuisine_id.isdigit() else None
    filters = ([cuisine_name] if cuisine_name else []) + [
        DIET_FILTERS[key][0].title() for key in checked_diets
    ]

    return render(request, "recipes/results.html", {
        "recipes": recipes,
        "query": query,
        "filters": filters,
    })


def about(request):
    return HttpResponse("You are at the about us page.")
