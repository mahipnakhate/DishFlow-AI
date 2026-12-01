from . import models
from .database import Base, SessionLocal, engine

ALLERGENS = [
    "Milk", "Egg", "Gluten", "Peanut", "Tree nuts", "Soy",
    "Fish", "Shellfish", "Sesame", "Mustard", "Sulphite",
]


def seed():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        for name in ALLERGENS:
            if not db.query(models.Allergen).filter_by(name=name).first():
                db.add(models.Allergen(name=name))
        db.commit()
    print("Allergens seeded")


if __name__ == "__main__":
    seed()