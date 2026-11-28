import secrets
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Category,
    Ingredient,
    Inventory,
    Product,
    ProductStatus,
    Role,
    SellerProfile,
    SkinConcern,
    SkinType,
    User,
    product_ingredients,
    product_skin_concerns,
    product_skin_types,
)

DEFAULT_CATEGORIES = (
    ("Cleansers", "Gentle wash products to remove excess oil, sunscreen, and debris."),
    ("Moisturizers", "Hydrating creams and lotions to support the skin barrier."),
    ("Serums", "Targeted treatment formulas for glow, hydration, and texture support."),
    ("Sunscreen", "Daily protection products designed to help guard against UV exposure."),
    ("Toners", "Lightweight hydrators and balancing formulas used after cleansing."),
)

DEFAULT_INGREDIENTS = (
    ("Aloe vera", "A soothing botanical ingredient commonly used in hydrating skincare."),
    ("Ceramides", "Lipid molecules that help support a strong skin barrier."),
    ("Glycerin", "A humectant that draws water into the skin and supports hydration."),
    ("Hyaluronic acid", "A hydrating humectant with a water-binding profile."),
    ("Niacinamide", "A form of vitamin B3 used to help support skin clarity and balance."),
    ("Vitamin C", "A brightening antioxidant often used in daytime skincare routines."),
    ("Salicylic acid", "A beta-hydroxy acid used for oil control and breakout support."),
    ("Tea tree oil", "A botanical ingredient often used in formulae intended for oily or breakout-prone skin."),
    ("Titanium dioxide", "A mineral UV filter commonly used in sunscreen formulas."),
    ("Zinc oxide", "A mineral UV filter often used in protective sunscreen products."),
)

DEFAULT_SKIN_TYPES = (
    ("Combination", "Skin with both oily and dry zones."),
    ("Dry", "Skin that often feels tight or flaky."),
    ("Normal", "Skin that is generally balanced."),
    ("Oily", "Skin that tends to produce excess oil."),
    ("Sensitive", "Skin that is prone to irritation or reactions."),
)

DEFAULT_SKIN_CONCERNS = (
    ("Acne and breakouts", "Blemishes, clogged pores, and recurring congestion."),
    ("Dark spots", "Uneven tone or visible pigment marks."),
    ("Dryness", "Dehydrated, rough, or flaky skin."),
    ("Fine lines", "Visible fine lines and early signs of aging."),
    ("Redness", "Visible redness or irritation."),
    ("Sensitivity", "Skin that reacts easily to products or environment."),
)

SEED_SELLERS = (
    (
        "seed.seller@dermasphere.app",
        "Dermal Atelier",
        "Dermal Atelier Bangladesh",
    ),
    (
        "seed.seller2@dermasphere.app",
        "Glow Harbor",
        "Glow Harbor Lab",
    ),
    (
        "seed.seller3@dermasphere.app",
        "Luna Skin Co.",
        "Luna Skin Co. BD",
    ),
)

VERIFIED_PRODUCT_IMAGES = {
    ("The Ordinary", "Buffet Serum"): "https://theordinary.com/dw/image/v2/BFKJ_PRD/on/demandware.static/-/Sites-deciem-master/default/dw68423659/Images/products/The%20Ordinary/rdn-multi-peptide-ha-serum-30ml.png?sw=900&sh=900&sm=fit",
    ("CeraVe", "Hydrating Facial Cleanser"): "https://www.cerave.com/-/media/project/loreal/brand-sites/cerave/americas/us/skincare/cleansers/hydrating-facial-cleanser/photos/2026/700x785/hfc-atf-1-700x785-v1.jpg?rev=6b7c77cf83ce4faebd7c20d7491af7a2",
    ("Paula's Choice", "Skin Perfecting 2% BHA Liquid"): "https://www.paulaschoice.com/dw/image/v2/BBNX_PRD/on/demandware.static/-/Sites-pc-catalog/default/dw954917ff/images/products/2-percent-bha-liquid-exfoliant-2010-L.png?sw=2000&sfrm=png",
    ("Aveeno", "Daily Moisturizing Lotion"): "https://images.ctfassets.net/j7jv1vcgqjb4/5Y2frHMBEtmNVYOmjITTCC/c0ef3ef875449a45db26b396da8404b5/22402_KEN_US_AVE_DM_Body_Lotion_FragFree_18oz_ATF_01.webp",
    ("Good Molecules", "Niacinamide Serum"): "https://dy6g3i6a1660s.cloudfront.net/p90xlt9pdd9gS1ksBxHGWwlgCWA/prod_p.jpg",
}

SEED_PRODUCTS = (
    {
        "brand": "The Ordinary",
        "name": "Buffet Serum",
        "description": "A peptide-rich serum developed to support hydration, smoothness, and an overall healthy-looking complexion.",
        "category": "Serums",
        "price": Decimal("1280.00"),
        "image_url": None,
        "benefits": "Helps support hydrated, smoother-looking skin with a lightweight finish.",
        "usage_instructions": "Apply 2-3 drops after cleansing and before moisturizer, morning and evening.",
        "cautions": "Patch test first and discontinue if irritation continues.",
        "skin_types": ["Dry", "Normal", "Combination", "Sensitive"],
        "skin_concerns": ["Dryness", "Fine lines", "Sensitivity"],
        "ingredients": ["Niacinamide", "Hyaluronic acid", "Ceramides", "Glycerin"],
        "stock": 18,
    },
    {
        "brand": "CeraVe",
        "name": "Hydrating Facial Cleanser",
        "description": "A gentle daily cleanser formulated with ceramides and hyaluronic acid to support comfort and softness.",
        "category": "Cleansers",
        "price": Decimal("950.00"),
        "image_url": None,
        "benefits": "Cleanses without stripping and helps support the skin barrier.",
        "usage_instructions": "Massage on damp skin, then rinse thoroughly with lukewarm water.",
        "cautions": "Avoid the eye area and stop use if irritation appears.",
        "skin_types": ["Dry", "Sensitive", "Normal"],
        "skin_concerns": ["Dryness", "Sensitivity"],
        "ingredients": ["Ceramides", "Hyaluronic acid", "Glycerin"],
        "stock": 27,
    },
    {
        "brand": "La Roche-Posay",
        "name": "Toleriane Double Repair Moisturizer",
        "description": "A creamy daily moisturizer engineered for dry, reactive skin that needs comfort and support.",
        "category": "Moisturizers",
        "price": Decimal("1680.00"),
        "image_url": None,
        "benefits": "Helps replenish hydration and support a healthy barrier throughout the day.",
        "usage_instructions": "Apply to cleansed skin on the face and neck after cleansing.",
        "cautions": "If you notice persistent burning or redness, stop use and seek professional advice.",
        "skin_types": ["Dry", "Sensitive", "Combination"],
        "skin_concerns": ["Dryness", "Redness", "Sensitivity"],
        "ingredients": ["Ceramides", "Niacinamide", "Glycerin"],
        "stock": 22,
    },
    {
        "brand": "Paula's Choice",
        "name": "Skin Perfecting 2% BHA Liquid",
        "description": "A leave-on exfoliating toner created to help refine texture and support a smoother-looking complexion.",
        "category": "Toners",
        "price": Decimal("1850.00"),
        "image_url": None,
        "benefits": "Helps smooth rough texture and support clarity for oily or breakout-prone skin.",
        "usage_instructions": "Apply to clean skin 1-2 times weekly using a cotton pad or fingertips.",
        "cautions": "Use sunscreen in the daytime and avoid excessive exfoliation.",
        "skin_types": ["Oily", "Combination", "Normal"],
        "skin_concerns": ["Acne and breakouts", "Fine lines"],
        "ingredients": ["Salicylic acid", "Glycerin"],
        "stock": 16,
    },
    {
        "brand": "La Roche-Posay",
        "name": "Anthelios Mineral Sunscreen SPF 50",
        "description": "A broad-spectrum mineral sunscreen for everyday comfort and reliable UV protection.",
        "category": "Sunscreen",
        "price": Decimal("2400.00"),
        "image_url": None,
        "benefits": "Protects against daily UV exposure while keeping the finish comfortable on face skin.",
        "usage_instructions": "Apply generously 15 minutes before sun exposure and reapply as directed.",
        "cautions": "Avoid eye contact and seek shade during prolonged exposure.",
        "skin_types": ["Sensitive", "Dry", "Normal", "Combination"],
        "skin_concerns": ["Redness", "Sensitivity"],
        "ingredients": ["Titanium dioxide", "Zinc oxide", "Niacinamide"],
        "stock": 20,
    },
    {
        "brand": "Neutrogena",
        "name": "Hydro Boost Gel Cream",
        "description": "A lightweight gel moisturizer that delivers a fresh, hydrated finish without feeling heavy.",
        "category": "Moisturizers",
        "price": Decimal("1100.00"),
        "image_url": None,
        "benefits": "Helps skin feel plump, refreshed, and well-hydrated throughout the day.",
        "usage_instructions": "Apply to damp skin after cleansing and before sunscreen.",
        "cautions": "Stop use if persistent stinging or irritation occurs.",
        "skin_types": ["Oily", "Combination", "Normal"],
        "skin_concerns": ["Dryness", "Fine lines"],
        "ingredients": ["Hyaluronic acid", "Glycerin"],
        "stock": 24,
    },
    {
        "brand": "Bioderma",
        "name": "Sensibio Gel Moussant",
        "description": "A low-foaming cleanser designed for skin that reacts easily to everyday washing.",
        "category": "Cleansers",
        "price": Decimal("1450.00"),
        "image_url": None,
        "benefits": "Cleanses gently without over-stripping delicate skin.",
        "usage_instructions": "Apply to damp skin, massage gently, and rinse with lukewarm water.",
        "cautions": "Patch test first and avoid contact with the eyes.",
        "skin_types": ["Sensitive", "Dry", "Combination"],
        "skin_concerns": ["Sensitivity", "Redness"],
        "ingredients": ["Aloe vera", "Glycerin"],
        "stock": 15,
    },
    {
        "brand": "Biossance",
        "name": "Squalane + Vitamin C Rose Oil",
        "description": "A glow-boosting facial oil to help brighten and smooth the look of dull skin.",
        "category": "Serums",
        "price": Decimal("3100.00"),
        "image_url": None,
        "benefits": "Helps create a brighter, softer-looking finish with a cushiony feel.",
        "usage_instructions": "Use 2-3 drops after serum and before moisturizer, especially at night.",
        "cautions": "Avoid eye contact and introduce gradually if you are new to facial oils.",
        "skin_types": ["Dry", "Normal", "Combination"],
        "skin_concerns": ["Dark spots", "Dryness", "Fine lines"],
        "ingredients": ["Vitamin C", "Aloe vera", "Glycerin"],
        "stock": 12,
    },
    {
        "brand": "Simple",
        "name": "Kind to Skin Refreshing Facial Wash",
        "description": "A straightforward, gentle face wash for everyday cleansing and skin comfort.",
        "category": "Cleansers",
        "price": Decimal("780.00"),
        "image_url": None,
        "benefits": "Cleanses without leaving the skin feeling tight or stripped.",
        "usage_instructions": "Massage on wet skin, then rinse and follow with moisturizer if needed.",
        "cautions": "Avoid using on very irritated or broken skin.",
        "skin_types": ["Sensitive", "Normal", "Dry"],
        "skin_concerns": ["Sensitivity", "Dryness"],
        "ingredients": ["Aloe vera", "Glycerin"],
        "stock": 29,
    },
    {
        "brand": "COSRX",
        "name": "Advanced Snail 92 All in One Cream",
        "description": "A rich but comfortable cream designed to replenish hydration and soothe dry skin.",
        "category": "Moisturizers",
        "price": Decimal("1350.00"),
        "image_url": None,
        "benefits": "Helps reduce dryness and improve the feel of softness across the skin.",
        "usage_instructions": "Use as the last step in your routine and reapply to dry zones as needed.",
        "cautions": "Avoid using on broken or highly irritated skin.",
        "skin_types": ["Dry", "Sensitive", "Normal"],
        "skin_concerns": ["Dryness", "Sensitivity", "Fine lines"],
        "ingredients": ["Aloe vera", "Ceramides", "Hyaluronic acid"],
        "stock": 19,
    },
    {
        "brand": "SkinCeuticals",
        "name": "C E Ferulic Serum",
        "description": "A radiant antioxidant serum designed for a brighter, smoother-looking complexion.",
        "category": "Serums",
        "price": Decimal("5600.00"),
        "image_url": None,
        "benefits": "Helps support the look of brightness and defend against daily oxidative stress.",
        "usage_instructions": "Apply 3-5 drops in the morning before sunscreen.",
        "cautions": "Patch test before regular use if sensitive to vitamin C.",
        "skin_types": ["Normal", "Dry", "Combination"],
        "skin_concerns": ["Dark spots", "Fine lines"],
        "ingredients": ["Vitamin C", "Niacinamide"],
        "stock": 11,
    },
    {
        "brand": "Aveeno",
        "name": "Daily Moisturizing Lotion",
        "description": "A classic daily lotion made to keep dry skin soft, comfortable, and supported.",
        "category": "Moisturizers",
        "price": Decimal("990.00"),
        "image_url": None,
        "benefits": "Helps leave skin soft and smooth without a heavy or greasy feel.",
        "usage_instructions": "Apply to clean skin as needed throughout the day.",
        "cautions": "Stop use if redness, itching, or discomfort continues.",
        "skin_types": ["Dry", "Sensitive", "Normal"],
        "skin_concerns": ["Dryness", "Sensitivity"],
        "ingredients": ["Aloe vera", "Glycerin"],
        "stock": 18,
    },
    {
        "brand": "The Body Shop",
        "name": "Tea Tree Skin Clearing Facial Wash",
        "description": "A purifying wash created to refresh oily skin and help support a clearer-looking complexion.",
        "category": "Cleansers",
        "price": Decimal("1100.00"),
        "image_url": None,
        "benefits": "Helps remove buildup and leaves skin feeling fresh without excessive tightness.",
        "usage_instructions": "Use twice daily on damp skin and follow with a light moisturizer.",
        "cautions": "Reduce frequency if your skin feels dry or tight.",
        "skin_types": ["Oily", "Combination"],
        "skin_concerns": ["Acne and breakouts"],
        "ingredients": ["Tea tree oil", "Glycerin"],
        "stock": 17,
    },
    {
        "brand": "Vichy",
        "name": "Mineral 89 Hyaluronic Acid Essence",
        "description": "A deeply hydrating essence for a comfortable, refreshed, and dewy-looking complexion.",
        "category": "Serums",
        "price": Decimal("2100.00"),
        "image_url": None,
        "benefits": "Helps replenish hydration and support a fresh, balanced appearance.",
        "usage_instructions": "Apply a few drops to clean, slightly damp skin before moisturizer.",
        "cautions": "Do not use on broken skin and stop if you notice persistent irritation.",
        "skin_types": ["Dry", "Normal", "Sensitive"],
        "skin_concerns": ["Dryness", "Redness"],
        "ingredients": ["Hyaluronic acid", "Glycerin"],
        "stock": 21,
    },
    {
        "brand": "Eminence",
        "name": "Stone Crop Hydrating Mist",
        "description": "A refreshing facial mist designed to revive skin and add an instant burst of hydration.",
        "category": "Toners",
        "price": Decimal("2300.00"),
        "image_url": None,
        "benefits": "Refreshes skin and adds a soft, hydrating veil for everyday comfort.",
        "usage_instructions": "Spray onto clean skin or over makeup any time you need a refresh.",
        "cautions": "Avoid spraying directly into the eyes.",
        "skin_types": ["Dry", "Sensitive", "Normal"],
        "skin_concerns": ["Dryness", "Sensitivity"],
        "ingredients": ["Aloe vera", "Glycerin"],
        "stock": 13,
    },
    {
        "brand": "Avene",
        "name": "Cleanance Sunscreen SPF 50",
        "description": "A lightweight sunscreen made for sensitive skin and everyday sun protection.",
        "category": "Sunscreen",
        "price": Decimal("2550.00"),
        "image_url": None,
        "benefits": "Offers broad-spectrum protection without a heavy or greasy finish.",
        "usage_instructions": "Apply generously before sun exposure and reapply after swimming or sweating.",
        "cautions": "If irritation occurs, stop use and consult a professional.",
        "skin_types": ["Oily", "Sensitive", "Combination"],
        "skin_concerns": ["Acne and breakouts", "Sensitivity", "Redness"],
        "ingredients": ["Niacinamide", "Titanium dioxide", "Zinc oxide"],
        "stock": 19,
    },
    {
        "brand": "AHA Skin",
        "name": "Glow Renewal Night Serum",
        "description": "A night serum that helps refine texture and support a more luminous complexion.",
        "category": "Serums",
        "price": Decimal("2460.00"),
        "image_url": None,
        "benefits": "Helps the skin look smoother and more even with a brighter finish.",
        "usage_instructions": "Apply 2-3 drops at night after cleansing and before moisturizer.",
        "cautions": "Use sunscreen the following day and avoid harsh over-exfoliation.",
        "skin_types": ["Normal", "Combination", "Dry"],
        "skin_concerns": ["Dark spots", "Fine lines"],
        "ingredients": ["Niacinamide", "Vitamin C", "Glycerin"],
        "stock": 16,
    },
    {
        "brand": "Nivea",
        "name": "Soft Caring Cream",
        "description": "A comforting cream that supports soft, balanced skin for everyday hydration.",
        "category": "Moisturizers",
        "price": Decimal("820.00"),
        "image_url": None,
        "benefits": "Leaves skin feeling smooth and replenished without a heavy finish.",
        "usage_instructions": "Apply after cleansing on slightly damp skin as needed.",
        "cautions": "If irritation continues, pause use and seek professional advice.",
        "skin_types": ["Dry", "Normal"],
        "skin_concerns": ["Dryness"],
        "ingredients": ["Glycerin", "Aloe vera"],
        "stock": 25,
    },
    {
        "brand": "Innisfree",
        "name": "Green Tea Balancing Skin Toner",
        "description": "A lightweight toner that helps refresh and keep skin feeling comfortable and balanced.",
        "category": "Toners",
        "price": Decimal("1260.00"),
        "image_url": None,
        "benefits": "Provides light hydration and a soft, balanced finish.",
        "usage_instructions": "Apply with hands or a cotton pad after cleansing, before serum.",
        "cautions": "If it stings or causes redness, stop use and patch test first.",
        "skin_types": ["Combination", "Normal", "Dry"],
        "skin_concerns": ["Dryness", "Fine lines"],
        "ingredients": ["Aloe vera", "Glycerin"],
        "stock": 20,
    },
    {
        "brand": "SkinMedica",
        "name": "HA5 Rejuvenating Hydrator",
        "description": "A hydration-first serum designed to cushion the skin and support a smoother appearance.",
        "category": "Serums",
        "price": Decimal("4200.00"),
        "image_url": None,
        "benefits": "Helps boost immediate hydration and soften the look of fine lines.",
        "usage_instructions": "Apply 2-3 drops to clean skin before moisturizer.",
        "cautions": "Patch test first, especially on sensitive skin.",
        "skin_types": ["Dry", "Normal", "Sensitive"],
        "skin_concerns": ["Dryness", "Fine lines", "Sensitivity"],
        "ingredients": ["Hyaluronic acid", "Glycerin"],
        "stock": 10,
    },
    {
        "brand": "Good Molecules",
        "name": "Niacinamide Serum",
        "description": "A simple serum for more balanced-looking skin and smoother-looking pores.",
        "category": "Serums",
        "price": Decimal("1190.00"),
        "image_url": None,
        "benefits": "Supports a more even-looking complexion and a balanced finish.",
        "usage_instructions": "Apply a few drops to clean skin once or twice daily.",
        "cautions": "Introduce slowly and avoid combining with harsh actives at first.",
        "skin_types": ["Oily", "Combination", "Normal"],
        "skin_concerns": ["Acne and breakouts", "Dark spots", "Fine lines"],
        "ingredients": ["Niacinamide", "Glycerin"],
        "stock": 23,
    },
    {
        "brand": "Hada Labo",
        "name": "Goku-jyun Lotion",
        "description": "A soothing hydration lotion made to support a plump, comfortable skin feel.",
        "category": "Toners",
        "price": Decimal("1100.00"),
        "image_url": None,
        "benefits": "Helps skin feel quenched and comfortable all day long.",
        "usage_instructions": "Apply to clean skin and seal with moisturizer if needed.",
        "cautions": "Use gently and patch test first if your skin is sensitive.",
        "skin_types": ["Dry", "Normal", "Sensitive"],
        "skin_concerns": ["Dryness", "Sensitivity"],
        "ingredients": ["Hyaluronic acid", "Glycerin"],
        "stock": 22,
    },
    {
        "brand": "Mizon",
        "name": "AHA 8% Peeling Serum",
        "description": "A gentle resurfacing serum designed to help improve the look of texture and tone.",
        "category": "Serums",
        "price": Decimal("1750.00"),
        "image_url": None,
        "benefits": "Supports a smoother-looking complexion and refined texture.",
        "usage_instructions": "Use 1-2 times weekly at night and do not exceed the label guidance.",
        "cautions": "Use sunscreen in the daytime and stop if irritation occurs.",
        "skin_types": ["Normal", "Combination", "Oily"],
        "skin_concerns": ["Dark spots", "Fine lines", "Acne and breakouts"],
        "ingredients": ["Aloe vera", "Vitamin C", "Glycerin"],
        "stock": 12,
    },
    {
        "brand": "Clinique",
        "name": "Moisture Surge 100H Hydrator",
        "description": "A comforting gel cream built for all-day hydration and a fresh, dewy finish.",
        "category": "Moisturizers",
        "price": Decimal("2600.00"),
        "image_url": None,
        "benefits": "Helps moisturize and soften skin while leaving a fresh finish.",
        "usage_instructions": "Apply after cleansing and use as needed throughout the day.",
        "cautions": "Avoid the eye area and stop use if irritation develops.",
        "skin_types": ["Dry", "Combination", "Normal"],
        "skin_concerns": ["Dryness", "Fine lines"],
        "ingredients": ["Hyaluronic acid", "Glycerin"],
        "stock": 15,
    },
    {
        "brand": "Glow Recipe",
        "name": "Watermelon Glow Pore-Tight Serum",
        "description": "A lightweight acid serum designed to clarify pores and support a smoother look.",
        "category": "Serums",
        "price": Decimal("2920.00"),
        "image_url": None,
        "benefits": "Helps refine texture and support a smoother, cleaner-looking finish.",
        "usage_instructions": "Apply a few drops to clean skin 2-3 times weekly as tolerated.",
        "cautions": "Use sunscreen during the day and avoid over-exfoliation.",
        "skin_types": ["Oily", "Combination", "Normal"],
        "skin_concerns": ["Acne and breakouts", "Fine lines", "Dark spots"],
        "ingredients": ["Niacinamide", "Aloe vera", "Glycerin"],
        "stock": 14,
    },
    {
        "brand": "Burt's Bees",
        "name": "Sensitive Skin Daily Cleanser",
        "description": "A mild facial cleanser designed for comfortable daily cleansing.",
        "category": "Cleansers",
        "price": Decimal("690.00"),
        "image_url": None,
        "benefits": "Helps remove buildup without leaving skin feeling overly tight.",
        "usage_instructions": "Massage over damp skin and rinse with lukewarm water.",
        "cautions": "Patch test first and stop use if irritation persists.",
        "skin_types": ["Sensitive", "Dry"],
        "skin_concerns": ["Sensitivity", "Dryness"],
        "ingredients": ["Aloe vera", "Glycerin"],
        "stock": 26,
    },
    {
        "brand": "Kiehl's",
        "name": "Ultra Facial Cream",
        "description": "A comfort-first moisturizer designed to restore hydration and protect the skin barrier.",
        "category": "Moisturizers",
        "price": Decimal("2980.00"),
        "image_url": None,
        "benefits": "Provides lasting hydration and a soft, smooth finish.",
        "usage_instructions": "Apply to clean skin morning and night, especially on dry areas.",
        "cautions": "If irritation occurs, stop use and consult a dermatologist.",
        "skin_types": ["Dry", "Normal", "Sensitive"],
        "skin_concerns": ["Dryness", "Sensitivity"],
        "ingredients": ["Ceramides", "Glycerin"],
        "stock": 18,
    },
    {
        "brand": "Etude House",
        "name": "Soon Jung pH 6.5 Whip Cleanser",
        "description": "A gentle foam cleanser created for comfortable everyday routines.",
        "category": "Cleansers",
        "price": Decimal("980.00"),
        "image_url": None,
        "benefits": "Gently cleanses while keeping the skin calm and balanced.",
        "usage_instructions": "Use at the start of your routine and follow with hydration.",
        "cautions": "Do not use on broken or very irritated skin.",
        "skin_types": ["Sensitive", "Dry", "Normal"],
        "skin_concerns": ["Sensitivity", "Dryness"],
        "ingredients": ["Aloe vera", "Ceramides"],
        "stock": 24,
    },
    {
        "brand": "Drunk Elephant",
        "name": "Protini Polypeptide Cream",
        "description": "A peptide-rich moisturizer made to support smoothness and a healthier-looking barrier.",
        "category": "Moisturizers",
        "price": Decimal("3450.00"),
        "image_url": None,
        "benefits": "Helps support soft, resilient skin and a smoother-looking texture.",
        "usage_instructions": "Apply to clean skin as the final step in the evening routine.",
        "cautions": "Patch test first if you are new to peptide-rich formulas.",
        "skin_types": ["Dry", "Normal", "Sensitive"],
        "skin_concerns": ["Fine lines", "Dryness"],
        "ingredients": ["Niacinamide", "Glycerin", "Ceramides"],
        "stock": 9,
    },
)


def _ensure_named_records(db: Session, model: type, records: tuple) -> None:
    existing_names = set(db.scalars(select(model.name)).all())
    db.add_all(
        model(name=name, description=description)
        for name, description in records
        if name not in existing_names
    )


def _ensure_seed_taxonomy(db: Session) -> None:
    _ensure_named_records(db, Category, DEFAULT_CATEGORIES)
    _ensure_named_records(db, Ingredient, DEFAULT_INGREDIENTS)
    _ensure_named_records(db, SkinType, DEFAULT_SKIN_TYPES)
    _ensure_named_records(db, SkinConcern, DEFAULT_SKIN_CONCERNS)


def _ensure_seed_sellers(db: Session) -> dict[str, str]:
    seller_map: dict[str, str] = {}
    for email, name, store_name in SEED_SELLERS:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            user = User(
                name=name,
                email=email,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                role=Role.SELLER,
                is_active=True,
            )
            db.add(user)
            db.flush()

        seller = db.scalar(select(SellerProfile).where(SellerProfile.user_id == user.id))
        if not seller:
            seller = SellerProfile(
                user_id=user.id,
                store_name=store_name,
                description="Thoughtful skincare essentials for everyday rituals.",
                verification_status="verified",
            )
            db.add(seller)
            db.flush()

        seller_map[store_name] = seller.id
    return seller_map


def _seed_products(db: Session) -> None:
    categories = {
        row.name: row.id for row in db.scalars(select(Category)).all()
    }
    ingredient_lookup = {
        row.name: row.id for row in db.scalars(select(Ingredient)).all()
    }
    skin_type_lookup = {
        row.name: row.id for row in db.scalars(select(SkinType)).all()
    }
    skin_concern_lookup = {
        row.name: row.id for row in db.scalars(select(SkinConcern)).all()
    }
    sellers = _ensure_seed_sellers(db)
    seller_ids = list(sellers.values())

    for idx, product_data in enumerate(SEED_PRODUCTS):
        if db.scalar(
            select(Product.id).where(
                Product.name == product_data["name"],
                Product.brand == product_data["brand"],
            )
        ):
            continue

        product = Product(
            seller_id=seller_ids[idx % len(seller_ids)],
            category_id=categories.get(product_data["category"]),
            name=product_data["name"],
            brand=product_data["brand"],
            description=product_data["description"],
            price=product_data["price"],
            image_url=VERIFIED_PRODUCT_IMAGES.get(
                (product_data["brand"], product_data["name"])
            ),
            benefits=product_data["benefits"],
            usage_instructions=product_data["usage_instructions"],
            cautions=product_data["cautions"],
            status=ProductStatus.APPROVED,
        )
        db.add(product)
        db.flush()

        db.add(
            Inventory(
                product_id=product.id,
                available_quantity=product_data["stock"],
                sold_quantity=0,
            )
        )

        ingredient_ids = [
            ingredient_lookup[name]
            for name in product_data["ingredients"]
            if name in ingredient_lookup
        ]
        skin_type_ids = [
            skin_type_lookup[name]
            for name in product_data["skin_types"]
            if name in skin_type_lookup
        ]
        concern_ids = [
            skin_concern_lookup[name]
            for name in product_data["skin_concerns"]
            if name in skin_concern_lookup
        ]

        if ingredient_ids:
            db.execute(
                product_ingredients.insert(),
                [
                    {"product_id": product.id, "ingredient_id": ingredient_id}
                    for ingredient_id in ingredient_ids
                ],
            )
        if skin_type_ids:
            db.execute(
                product_skin_types.insert(),
                [
                    {"product_id": product.id, "skin_type_id": skin_type_id}
                    for skin_type_id in skin_type_ids
                ],
            )
        if concern_ids:
            db.execute(
                product_skin_concerns.insert(),
                [
                    {"product_id": product.id, "skin_concern_id": skin_concern_id}
                    for skin_concern_id in concern_ids
                ],
            )


def seed_default_catalog(db: Session) -> None:
    _ensure_seed_taxonomy(db)
    db.flush()
    _seed_products(db)
