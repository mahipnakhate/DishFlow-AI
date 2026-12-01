from pydantic import BaseModel, ConfigDict


class AllergenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class IngredientCreate(BaseModel):
    name: str
    allergen_ids: list[int] = []


class IngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    allergens: list[AllergenOut]


class DishIngredientIn(BaseModel):
    ingredient_id: int
    is_removable: bool = False
    substitute_id: int | None = None


class DishCreate(BaseModel):
    name: str
    description: str | None = None
    price: float
    ingredients: list[DishIngredientIn]


class DishIngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    is_removable: bool
    ingredient: IngredientOut
    substitute: IngredientOut | None = None


class DishOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None
    price: float
    is_available: bool
    ingredients: list[DishIngredientOut]