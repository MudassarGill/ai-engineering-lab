"""Model-specific churn classifiers and their training-only preprocessing."""

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import AdaBoostClassifier, GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler, StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier


def classification_models(seed=42):
    """Return unfitted pipelines, preprocessing descriptions, and optional failures."""
    specs = {
        "Dummy": (DummyClassifier(strategy="prior"), None),
        "Logistic regression": (LogisticRegression(max_iter=1000, random_state=seed), StandardScaler()),
        "KNN": (KNeighborsClassifier(n_neighbors=25, weights="distance", n_jobs=1), RobustScaler()),
        "Gaussian Naive Bayes": (GaussianNB(), None),
        "SVM": (SVC(C=1, gamma="scale", random_state=seed), StandardScaler()),
        "Decision tree": (DecisionTreeClassifier(max_depth=5, min_samples_leaf=25, random_state=seed), None),
        "Random forest": (RandomForestClassifier(n_estimators=90, min_samples_leaf=12, random_state=seed, n_jobs=1), None),
        "AdaBoost": (AdaBoostClassifier(n_estimators=70, learning_rate=0.4, random_state=seed), None),
        "Gradient boosting": (GradientBoostingClassifier(n_estimators=80, max_depth=2, random_state=seed), None),
    }
    skipped = {}
    try:
        from xgboost import XGBClassifier
        specs["XGBoost"] = (XGBClassifier(n_estimators=80, max_depth=3, n_jobs=1, random_state=seed), None)
    except (ImportError, OSError) as error:
        skipped["XGBoost"] = str(error)
    try:
        from catboost import CatBoostClassifier
        specs["CatBoost"] = (CatBoostClassifier(iterations=80, depth=4, verbose=False,
                                                 thread_count=1, allow_writing_files=False, random_seed=seed), None)
    except (ImportError, OSError) as error:
        skipped["CatBoost"] = str(error)

    models = {}
    for name, (classifier, scaler) in specs.items():
        steps = [("impute", SimpleImputer(strategy="median", add_indicator=True))]
        if scaler is not None:
            steps.append(("scale", scaler))
        steps.append(("model", classifier))
        models[name] = Pipeline(steps)
    return models, skipped


def smote_models(seed=42):
    """Compare numeric logistic regression with and without fit-time SMOTE."""
    try:
        from imblearn.over_sampling import SMOTE
        from imblearn.pipeline import Pipeline as ResamplingPipeline
    except (ImportError, OSError) as error:
        return {}, {"SMOTE + logistic regression": str(error)}

    # Use the same numeric preprocessing in both arms. Avoid interpolating
    # binary missingness indicators as if they were continuous measurements.
    baseline = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("model", LogisticRegression(max_iter=1000, random_state=seed)),
    ])
    resampled = ResamplingPipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("smote", SMOTE(random_state=seed, k_neighbors=5)),
        ("model", LogisticRegression(max_iter=1000, random_state=seed)),
    ])
    return {"Matched logistic control": baseline, "SMOTE + logistic regression": resampled}, {}
