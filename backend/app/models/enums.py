import enum


class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"
    EXPERT = "expert"
    INSTITUTION = "institution"


class FluxType(str, enum.Enum):
    REVENU = "revenu"
    DEPENSE = "depense"
    DETTE = "dette"


class AssetType(str, enum.Enum):
    CASH = "cash"
    BANK = "bank"
    SAVINGS = "savings"
    GOLD_STORED = "gold_stored"
    GOLD_WORN = "gold_worn"
    SILVER = "silver"
    INVESTMENT = "investment"
    STOCK = "stock"
    OTHER = "other"


class AuditAction(str, enum.Enum):
    LOGIN = "login"
    LOGOUT = "logout"
    REGISTER = "register"
    PROFILE_UPDATE = "profile_update"
    CALCULATION_CREATE = "calculation_create"
    CALCULATION_UPDATE = "calculation_update"
    ACCOUNT_DELETE = "account_delete"
    ADMIN_ACTION = "admin_action"
    MCP_TOOL_CALL = "mcp_tool_call"
