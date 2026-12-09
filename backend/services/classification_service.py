"""TF-IDF + Logistic Regression civic complaint classifier and department mapper."""

from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from backend.config import get_settings


CATEGORIES: List[str] = [
    "Road damage",
    "Drainage",
    "Waterlogging",
    "Waste",
    "Streetlight",
    "Water supply",
    "Other",
]

DEPARTMENT_MAP: Dict[str, str] = {
    "Road damage": "Public Works",
    "Drainage": "Drainage Department",
    "Waste": "Sanitation",
    "Streetlight": "Electrical",
    "Water supply": "Water Supply",
    "Water leakage": "Water Supply",
    "Waterlogging": "Drainage / Public Works",
    "Other": "General Civic Response",
}

# Domain training corpus covering civic issues and Bhilai/Indian municipal terminology
TRAINING_SAMPLES: List[Tuple[str, str]] = [
    # Road damage
    ("Deep pothole on main road causing bikes to skid near traffic signal", "Road damage"),
    ("Asphalt surface broken and cracked across two lanes near market", "Road damage"),
    ("Large crater on carriageway after heavy trucks passed road collapsing", "Road damage"),
    ("Damaged speed breaker and exposed rebar on sector road", "Road damage"),
    ("Road cave-in near bridge approach creating dangerous pit for vehicles", "Road damage"),
    ("Broken pavement tiles and uneven sidewalk posing trip hazard", "Road damage"),
    ("Freshly tarred road washed away leaving loose gravel and potholes", "Road damage"),
    ("Sinkhole forming on road edge near bus stop", "Road damage"),
    ("Severe cracks and sunken road slab outside hospital gate", "Road damage"),
    # Drainage
    ("Blocked roadside drain overflowing with foul black sewage water", "Drainage"),
    ("Choked stormwater nallah emitting unbearable stench near houses", "Drainage"),
    ("Open manhole without cover on drainage line near school", "Drainage"),
    ("Clogged gutter and broken drain slab spilling wastewater onto lane", "Drainage"),
    ("Sewer line choked behind residential block sewage backing up", "Drainage"),
    ("Drainage chamber overflowing continuously with silt and plastic waste", "Drainage"),
    ("Damaged culvert and blocked drain pipe causing sewage stagnation", "Drainage"),
    ("Storm drain blocked with debris and sludge near commercial complex", "Drainage"),
    ("Broken drain cover and foul sewage leak along street", "Drainage"),
    # Waterlogging
    ("Knee deep rainwater logging on main road blocking traffic movement", "Waterlogging"),
    ("Severe waterlogging outside railway underpass after rain vehicles stalled", "Waterlogging"),
    ("Entire lane flooded with stagnant rainwater entering ground floor shops", "Waterlogging"),
    ("Heavy water accumulation at intersection making pedestrian crossing impossible", "Waterlogging"),
    ("Flooded low-lying street with submerged parked scooters after downpour", "Waterlogging"),
    ("Standing rainwater pool covering full width of avenue for two days", "Waterlogging"),
    ("Road submerged under ankle deep water near roundabout", "Waterlogging"),
    ("Persistent waterlogging near bus stand causing traffic jam", "Waterlogging"),
    # Waste
    ("Uncollected garbage pile rotting on street corner for four days", "Waste"),
    ("Overflowing municipal dustbin attracting stray dogs and flies", "Waste"),
    ("Dumping of household trash and plastic waste on vacant plot", "Waste"),
    ("Solid waste heap blocking footpath and spreading foul odor", "Waste"),
    ("Sanitation vehicle has not collected kachra from lane this week", "Waste"),
    ("Construction debris and biomedical waste dumped near park", "Waste"),
    ("Dead animal carcass and garbage rotting near residential gate", "Waste"),
    ("Overflowing community waste container spilling onto street", "Waste"),
    # Streetlight
    ("Streetlight pole not glowing for past five nights dark stretch", "Streetlight"),
    ("Multiple LED street lamps flickering and dead along main avenue", "Streetlight"),
    ("Pitch dark road at night because street light circuit failed", "Streetlight"),
    ("Broken streetlight pole leaning dangerously with exposed wires", "Streetlight"),
    ("High mast tower light at chowk completely off after sunset", "Streetlight"),
    ("Street lamp timer malfunctioning lights stay off all night", "Streetlight"),
    ("Dark alley near school gate due to fused street lights", "Streetlight"),
    ("Sparking streetlight junction box and non-working pole lights", "Streetlight"),
    # Water supply
    ("Main drinking water pipeline burst flooding street and wasting clean water", "Water supply"),
    ("No municipal tap water supply in sector houses since yesterday morning", "Water supply"),
    ("Muddy and contaminated drinking water coming from household taps", "Water supply"),
    ("Severe water leakage from underground supply valve near junction", "Water supply"),
    ("Low water pressure in morning supply overhead tanks remain empty", "Water supply"),
    ("Broken public standpost continuously gushing clean drinking water", "Water supply"),
    ("Leaking municipal water pipe soaking foundation wall", "Water supply"),
    ("Foul smelling turbid tap water supplied to residential quarters", "Water supply"),
    # Other
    ("Fallen tree branch blocking residential lane park fence damaged", "Other"),
    ("Unauthorized loudspeaker noise late at night near community hall", "Other"),
    ("Stray cattle herd blocking highway intersection creating hazard", "Other"),
    ("Broken public park bench and damaged playground swing", "Other"),
    ("Abandoned rusted vehicle parked on street for months", "Other"),
    ("Illegal encroachment on public footpath by temporary stalls", "Other"),
    ("Beehive hazard near primary school entrance needs safe removal", "Other"),
    ("Public toilet facility locked and lacking basic maintenance", "Other"),
]


class ComplaintClassifier:
    """Explainable TF-IDF + Logistic Regression complaint classifier."""

    def __init__(self) -> None:
        texts = [t for t, _ in TRAINING_SAMPLES]
        labels = [lbl for _, lbl in TRAINING_SAMPLES]
        self.pipeline: Pipeline = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        lowercase=True,
                        stop_words="english",
                        sublinear_tf=True,
                    ),
                ),
                (
                    "clf",
                    LogisticRegression(
                        C=3.0,
                        max_iter=1000,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        )
        self.pipeline.fit(texts, labels)
        self.classes_: List[str] = list(self.pipeline.named_steps["clf"].classes_)

    def classify(
        self,
        description: str,
        citizen_category: Optional[str] = None,
        low_confidence_threshold: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Classify complaint text and handle low-confidence predictions."""
        settings = get_settings()
        threshold = (
            low_confidence_threshold
            if low_confidence_threshold is not None
            else settings.classifier_low_confidence_threshold
        )

        cleaned = description.strip()
        probs = self.pipeline.predict_proba([cleaned])[0]
        ranked_indices = np.argsort(probs)[::-1]
        top_idx = int(ranked_indices[0])
        second_idx = int(ranked_indices[1])

        raw_predicted = self.classes_[top_idx]
        top_conf = float(probs[top_idx])
        second_cat = self.classes_[second_idx]
        second_conf = float(probs[second_idx])

        # Extract top contributing n-grams for explainability
        vectorizer: TfidfVectorizer = self.pipeline.named_steps["tfidf"]
        clf: LogisticRegression = self.pipeline.named_steps["clf"]
        vec = vectorizer.transform([cleaned])
        feature_names = vectorizer.get_feature_names_out()
        class_coef = clf.coef_[top_idx]
        nonzero = vec.nonzero()[1]
        token_scores = [
            (feature_names[i], float(vec[0, i] * class_coef[i])) for i in nonzero
        ]
        token_scores.sort(key=lambda x: x[1], reverse=True)
        top_tokens = [tok for tok, score in token_scores[:5] if score > 0]

        is_low_confidence = top_conf < threshold
        final_category = raw_predicted
        resolution_note = "Model prediction met confidence threshold."

        normalized_citizen = normalize_category(citizen_category)
        if is_low_confidence:
            if normalized_citizen and normalized_citizen in CATEGORIES:
                final_category = normalized_citizen
                resolution_note = (
                    f"Model confidence ({top_conf:.2f}) was below {threshold:.2f}; "
                    f"adopted citizen-selected category '{normalized_citizen}'."
                )
            elif top_conf < 0.25:
                final_category = "Other"
                resolution_note = (
                    f"Very low confidence ({top_conf:.2f}); routed to 'Other' for manual triage."
                )
            else:
                resolution_note = (
                    f"Low confidence ({top_conf:.2f} < {threshold:.2f}); flagged for admin review."
                )

        return {
            "predicted_category": final_category,
            "raw_model_category": raw_predicted,
            "confidence": round(top_conf, 4),
            "is_low_confidence": is_low_confidence,
            "runner_up": {"category": second_cat, "confidence": round(second_conf, 4)},
            "top_evidence_terms": top_tokens,
            "all_probabilities": {
                self.classes_[i]: round(float(probs[i]), 4)
                for i in ranked_indices
            },
            "resolution_note": resolution_note,
        }


def normalize_category(category: Optional[str]) -> Optional[str]:
    """Normalize category strings including synonym 'Water leakage'."""
    if not category:
        return None
    stripped = category.strip()
    if stripped.lower() in {"water leakage", "water leak", "water supply"}:
        return "Water supply"
    for cat in CATEGORIES:
        if cat.lower() == stripped.lower():
            return cat
    return None


def map_department(category: str) -> str:
    """Map a civic category to its responsible municipal department."""
    if category in DEPARTMENT_MAP:
        return DEPARTMENT_MAP[category]
    norm = normalize_category(category)
    if norm and norm in DEPARTMENT_MAP:
        return DEPARTMENT_MAP[norm]
    return "General Civic Response"


@lru_cache
def get_classifier() -> ComplaintClassifier:
    """Singleton cached classifier instance."""
    return ComplaintClassifier()
