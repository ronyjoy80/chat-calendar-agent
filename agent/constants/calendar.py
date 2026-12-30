"""Google Calendar vocabulary: colour ids, the category colour map, event fields and API names."""

from types import MappingProxyType

from agent.constants.base import ConstantNamespace
from agent.constants.categories import ColourWord, TaskCategory


class EventColourId(ConstantNamespace):
    """Google Calendar event colour ids (the names are the ones the Calendar app shows)."""

    LAVENDER = "1"
    SAGE = "2"
    GRAPE = "3"
    FLAMINGO = "4"
    BANANA = "5"
    TANGERINE = "6"
    PEACOCK = "7"
    GRAPHITE = "8"
    BLUEBERRY = "9"
    BASIL = "10"
    TOMATO = "11"


class CategoryColour(ConstantNamespace):
    """Which colour each kind of task gets, and the colour for items that need your attention."""

    BY_CATEGORY = MappingProxyType(
        {
            TaskCategory.WORK: EventColourId.BLUEBERRY,
            TaskCategory.DEADLINE: EventColourId.TOMATO,
            TaskCategory.HEALTH: EventColourId.BASIL,
            TaskCategory.FINANCE: EventColourId.BANANA,
            TaskCategory.FAMILY: EventColourId.FLAMINGO,
            TaskCategory.TRAVEL: EventColourId.PEACOCK,
            TaskCategory.ERRAND: EventColourId.TANGERINE,
            TaskCategory.LEARNING: EventColourId.GRAPE,
            TaskCategory.PERSONAL: EventColourId.SAGE,
        }
    )
    FALLBACK = EventColourId.SAGE
    NEEDS_REVIEW = EventColourId.GRAPHITE


class ColourWordMap(ConstantNamespace):
    """The colour you name ("make it red") and the Google Calendar colour it becomes, both ways."""

    BY_WORD = MappingProxyType(
        {
            ColourWord.RED: EventColourId.TOMATO,
            ColourWord.PINK: EventColourId.FLAMINGO,
            ColourWord.ORANGE: EventColourId.TANGERINE,
            ColourWord.YELLOW: EventColourId.BANANA,
            ColourWord.GREEN: EventColourId.BASIL,
            ColourWord.LIGHT_GREEN: EventColourId.SAGE,
            ColourWord.BLUE: EventColourId.BLUEBERRY,
            ColourWord.LIGHT_BLUE: EventColourId.PEACOCK,
            ColourWord.PURPLE: EventColourId.GRAPE,
            ColourWord.LAVENDER: EventColourId.LAVENDER,
            ColourWord.GREY: EventColourId.GRAPHITE,
        }
    )
    BY_ID = MappingProxyType(
        {
            EventColourId.TOMATO: ColourWord.RED,
            EventColourId.FLAMINGO: ColourWord.PINK,
            EventColourId.TANGERINE: ColourWord.ORANGE,
            EventColourId.BANANA: ColourWord.YELLOW,
            EventColourId.BASIL: ColourWord.GREEN,
            EventColourId.SAGE: ColourWord.LIGHT_GREEN,
            EventColourId.BLUEBERRY: ColourWord.BLUE,
            EventColourId.PEACOCK: ColourWord.LIGHT_BLUE,
            EventColourId.GRAPE: ColourWord.PURPLE,
            EventColourId.LAVENDER: ColourWord.LAVENDER,
            EventColourId.GRAPHITE: ColourWord.GREY,
        }
    )


class CalendarField(ConstantNamespace):
    """Field names of a Google Calendar event resource."""

    ID = "id"
    SUMMARY = "summary"
    DESCRIPTION = "description"
    LOCATION = "location"
    START = "start"
    END = "end"
    DATE = "date"
    DATE_TIME = "dateTime"
    TIME_ZONE = "timeZone"
    COLOR_ID = "colorId"
    EXTENDED_PROPERTIES = "extendedProperties"
    PRIVATE = "private"
    SOURCE = "source"
    SOURCE_MESSAGE = "sourceMessageId"
    ITEMS = "items"
    STATUS = "status"
    TRANSPARENCY = "transparency"
    ATTENDEES = "attendees"
    SELF = "self"
    RESPONSE_STATUS = "responseStatus"


class CalendarValue(ConstantNamespace):
    """Fixed values the agent writes into events."""

    SOURCE_AGENT = "whatsapp-agent"
    # Read when looking for clashes: these events do not take up your time.
    TRANSPARENT = "transparent"
    CANCELLED = "cancelled"
    DECLINED = "declined"
    ORDER_BY_START = "startTime"


class CalendarApi(ConstantNamespace):
    """Names and addresses of the Google Calendar API and Google's OAuth endpoints."""

    SERVICE_NAME = "calendar"
    VERSION = "v3"
    SCOPE = "https://www.googleapis.com/auth/calendar.events"
    AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URI = "https://oauth2.googleapis.com/token"


class CredentialField(ConstantNamespace):
    """Keys of the GOOGLE_CALENDAR_CREDENTIALS secret (OAuth client plus your refresh token)."""

    CLIENT_ID = "client_id"
    CLIENT_SECRET = "client_secret"
    REFRESH_TOKEN = "refresh_token"


class EventText(ConstantNamespace):
    """Text the agent writes into event titles and descriptions."""

    URGENT_TITLE = "‼ {}"
    SOURCE_LINE = "Added from your WhatsApp message."
    NEEDS_DATE_LINE = "No date was given, so this is on today. Move it when you know the date."
    REVIEW_LINE = "The agent was not sure about this one. Please check it."
    VOICE_NOTE_LINE = "Voice note: {}"
    NO_TITLE = "(no title)"
    ID_SEED = "{}#{}"


class EventIdFormat(ConstantNamespace):
    """Shape of the fixed event ids (Google allows base32hex characters only)."""

    PADDING = "="
