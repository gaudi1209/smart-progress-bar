from .models import BarTheme, ColorScheme

THEMES: dict[str, BarTheme] = {
    "morandi-teal": BarTheme(
        name="morandi-teal", label="莫兰迪蓝绿",
        scheme=ColorScheme(played_bg="#7d9d9c", unplayed_bg="#d4d2cd", played_text="#fefefe", unplayed_text="#4a4a47", indicator="#8b9a7d", separator="#fefefe"),
    ),
    "morandi-green": BarTheme(
        name="morandi-green", label="莫兰迪绿",
        scheme=ColorScheme(played_bg="#8b9a7d", unplayed_bg="#d4d2cd", played_text="#fefefe", unplayed_text="#4a4a47", indicator="#7d9d9c", separator="#fefefe"),
    ),
    "morandi-pink": BarTheme(
        name="morandi-pink", label="莫兰迪粉",
        scheme=ColorScheme(played_bg="#c4a7a7", unplayed_bg="#d4d2cd", played_text="#fefefe", unplayed_text="#4a4a47", indicator="#8b9a7d", separator="#fefefe"),
    ),
    "tech-blue": BarTheme(
        name="tech-blue", label="科技蓝",
        scheme=ColorScheme(played_bg="#2563EB", unplayed_bg="#64748B", played_text="#FFFFFF", unplayed_text="#E2E8F0", indicator="#10B981", separator="#FFFFFF"),
    ),
    "vibrant-orange": BarTheme(
        name="vibrant-orange", label="活力橙",
        scheme=ColorScheme(played_bg="#EA580C", unplayed_bg="#78716C", played_text="#FFFFFF", unplayed_text="#FED7AA", indicator="#FACC15", separator="#FFFFFF"),
    ),
    "elegant-purple": BarTheme(
        name="elegant-purple", label="优雅紫",
        scheme=ColorScheme(played_bg="#7C3AED", unplayed_bg="#6B7280", played_text="#FFFFFF", unplayed_text="#DDD6FE", indicator="#A78BFA", separator="#FFFFFF"),
    ),
    "fresh-green": BarTheme(
        name="fresh-green", label="清新绿",
        scheme=ColorScheme(played_bg="#059669", unplayed_bg="#6B7280", played_text="#FFFFFF", unplayed_text="#A7F3D0", indicator="#34D399", separator="#FFFFFF"),
    ),
    "classic-dark": BarTheme(
        name="classic-dark", label="经典黑",
        scheme=ColorScheme(played_bg="#374151", unplayed_bg="#9CA3AF", played_text="#F9FAFB", unplayed_text="#E5E7EB", indicator="#60A5FA", separator="#D1D5DB"),
    ),
    "sakura-pink": BarTheme(
        name="sakura-pink", label="樱花粉",
        scheme=ColorScheme(played_bg="#EC4899", unplayed_bg="#9CA3AF", played_text="#FFFFFF", unplayed_text="#FBCFE8", indicator="#F472B6", separator="#FFFFFF"),
    ),
    "warm-brown": BarTheme(
        name="warm-brown", label="暖棕",
        scheme=ColorScheme(played_bg="#92400E", unplayed_bg="#A8A29E", played_text="#FEF3C7", unplayed_text="#F5F5F4", indicator="#D97706", separator="#FEF3C7"),
    ),
}

DEFAULT_THEME = "morandi-teal"


def get_theme(name: str | None = None) -> BarTheme:
    return THEMES.get(name or DEFAULT_THEME, THEMES[DEFAULT_THEME])


def list_themes() -> list[BarTheme]:
    return list(THEMES.values())
