import os
from typing import Any, Dict
from dotenv import load_dotenv
from app.exceptions import ConfigError


load_dotenv()


def get_env(key: str, default: Any = None, required: bool = False) -> Any:
    """
    Retrieve an environment variable with validation.

    Args:
        key: Environment variable key.
        default: Default value if the key is not present.
        required: If True and the variable is not found, raise an exception.

    Returns:
        The value of the environment variable.

    Raises:
        ConfigError: If the variable is required but not found.
    """
    value = os.environ.get(key, default)

    if required and value is None:
        raise ConfigError(f"Variable de entorno requerida no encontrada: {key}")

    return value


class Config:
    """Application configuration settings."""
    POSITIONS_MODEL_PATH = get_env("POSITIONS_MODEL_PATH", required=True)
    PHYSICAL_CONDITIONS_MODEL_PATH = get_env("PHYSICAL_CONDITIONS_MODEL_PATH", required=True)
    # Scalers are embedded in JSON (nearest-centroid) artifacts; a separate
    # scaler file is only needed for legacy pickled scikit-learn models.
    POSITIONS_SCALER_PATH = get_env("POSITIONS_SCALER_PATH", "")
    PHYSICAL_CONDITIONS_SCALER_PATH = get_env("PHYSICAL_CONDITIONS_SCALER_PATH", "")

    DEBUG = get_env("DEBUG", "false").lower() == "true"
    HOST = get_env("HOST", "0.0.0.0")
    PORT = int(get_env("PORT", "5000"))

    OPENAI_API_KEY = get_env("OPENAI_API_KEY")
    # Optional narrative layer. A low temperature limits run-to-run variability;
    # the prescriptions themselves are deterministic (app/domain/constants.py).
    LLM_MODEL = get_env("LLM_MODEL", "gpt-4o")
    LLM_TEMPERATURE = float(get_env("LLM_TEMPERATURE", "0.2"))
    LLM_MAX_TOKENS = int(get_env("LLM_MAX_TOKENS", "900"))
    LLM_TIMEOUT = int(get_env("LLM_TIMEOUT", "30"))

    REQUEST_TIMEOUT = int(get_env("REQUEST_TIMEOUT", "10"))
    MAX_CONTENT_LENGTH = int(get_env("MAX_CONTENT_LENGTH", "1024000"))

    @classmethod
    def validate(cls) -> Dict[str, str]:
        """
        Validate that all required configuration settings are present.

        Returns:
            A dictionary with found errors.
        """
        errors = {}
        required_settings = ["POSITIONS_MODEL_PATH", "PHYSICAL_CONDITIONS_MODEL_PATH"]
        for model_key, scaler_key in (("POSITIONS_MODEL_PATH", "POSITIONS_SCALER_PATH"),
                                      ("PHYSICAL_CONDITIONS_MODEL_PATH", "PHYSICAL_CONDITIONS_SCALER_PATH")):
            if str(getattr(cls, model_key, "") or "").lower().endswith(".pkl"):
                required_settings.append(scaler_key)

        for setting in required_settings:
            value = getattr(cls, setting, None)
            if value is None or value == "":
                errors[setting] = "Este valor es requerido"
            elif setting.endswith("_PATH") and not os.path.exists(value):
                errors[setting] = f"Archivo no encontrado: {value}"

        return errors