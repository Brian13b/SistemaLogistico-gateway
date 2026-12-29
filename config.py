import os
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # URLs de tus microservicios
    GESTION_SERVICE_URL: str = os.getenv("GESTION_SERVICE_URL", "http://localhost:8001")
    FACTURACION_SERVICE_URL: str = os.getenv("FACTURACION_SERVICE_URL", "http://localhost:8003")
    TRACKING_SERVICE_URL: str = os.getenv("TRACKING_SERVICE_URL", "http://localhost:8002")
    
    # Configuración del Gateway
    GATEWAY_HOST: str = os.getenv("GATEWAY_HOST", "localhost")
    GATEWAY_PORT: int = os.getenv("GATEWAY_PORT", 8000)
    
    # CORS
    # Texto separado por comas (también se acepta el formato de lista JSON)
    ALLOWED_ORIGINS: str = os.getenv("ALLOWED_ORIGINS", "*")

    @property
    def origenes(self) -> List[str]:
        limpio = self.ALLOWED_ORIGINS.strip().strip("[]")
        return [o.strip().strip("\"'") for o in limpio.split(",") if o.strip()]
    
    # Timeouts
    REQUEST_TIMEOUT: int = 30
    HEALTH_CHECK_TIMEOUT: int = 5
    
    # Autenticación
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "") 
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")  
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "30")) 
    
    # Rate Limiting
    # Límite de intentos de inicio de sesión / recuperación por usuario e IP
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_WINDOW_SECONDS: int = 300
    
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()