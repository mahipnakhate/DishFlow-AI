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
    image_url: str | None = None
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
    image_url: str | None = None
    price: float
    is_available: bool
    ingredients: list[DishIngredientOut]


class AllergyProfile(BaseModel):
    allergen_ids: list[int] = []
    custom_items: list[str] = []


class IngredientInfo(BaseModel):
    name: str
    allergens: list[str] = []
    flagged: bool = False
    removable: bool = False


class DishCheckOut(BaseModel):
    dish_id: int
    name: str
    description: str | None = None
    image_url: str | None = None
    price: float
    status: str  # safe | modifiable | not_suitable | unknown
    modifications: list[str] = []
    blocked_by: list[str] = []
    ingredients: list[IngredientInfo] = []


class MenuCheckOut(BaseModel):
    dishes: list[DishCheckOut]
    unverified_items: list[str] = []

class NewUser(BaseModel):
    name: str
    email: str
    password: str


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    role: str
    name: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    is_active: bool