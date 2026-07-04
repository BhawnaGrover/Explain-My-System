from __future__ import annotations

from enum import Enum


class GraphRelationshipType(str, Enum):
    IMPORTS = "IMPORTS"
    CALLS = "CALLS"
    INHERITS = "INHERITS"
    IMPLEMENTS = "IMPLEMENTS"
    USES = "USES"
    QUERIES = "QUERIES"
    DEPENDS_ON = "DEPENDS_ON"


class GraphNodeType(str, Enum):
    REPOSITORY = "Repository"
    DIRECTORY = "Directory"
    FILE = "File"
    CLASS = "Class"
    FUNCTION = "Function"
    API = "API"
    DATABASE = "Database"
    ENVIRONMENT_VARIABLE = "EnvironmentVariable"
    EXTERNAL_SERVICE = "ExternalService"
