"""Shared Flask extension instances.

Instances are created here (unbound) and wired to the app in ``create_app``.
Importing extension objects from this module avoids circular imports.
"""
from flask_jwt_extended import JWTManager
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import MetaData

# Use a predictable naming convention so auto-generated constraint names are
# stable and portable across databases.
naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

db = SQLAlchemy(metadata=MetaData(naming_convention=naming_convention))
jwt = JWTManager()
