# Good morning – made with Emkay Blocks (https://blocks.emkay.ai).
# The blocks are in blocks.json in the repository; open it in Emkay Blocks to change them.
from datetime import timedelta
from ovos_utils.time import now_local
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill


def _today(skill):
    """Today's date in words, in the skill's language."""
    from ovos_utils.time import now_local
    from ovos_date_parser import nice_date
    return nice_date(now_local(), skill.lang)


def _next_time(hour, minute):
    """The next time it is hour:minute, where Emkay is."""
    now = now_local()
    then = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return then if then > now else then + timedelta(days=1)


def _date_words(skill, what):
    """The weekday, the month or the time now, in words in the skill's language."""
    from ovos_utils.time import now_local
    from ovos_date_parser import nice_month, nice_time, nice_weekday
    now, lang = now_local(), skill.lang
    if what == "time":
        return nice_time(now, lang, speech=True, use_24hour=skill.time_format == "full")
    word = nice_month(now, lang) if what == "month" else nice_weekday(now, lang)
    # a weekday or a month is written small, but in English and German
    return word if lang[:2] in ("en", "de") else word.lower()


class GoodMorningSkill(OVOSSkill):
    def initialize(self):
        # the skill's variables: there between sentences while the skill runs
        self.date = None
        self.time = None
        self.schedule_repeating_event(self._every_day, _next_time(7, 0), 24 * 60 * 60, name="_every_day")
        # the settings: what they are until someone changes them in the control panel (settingsmeta.json)
        self.settings.setdefault("say_the_date", True)

    @intent_handler("what_day_is_it.intent")
    def handle_what_day_is_it(self, message):
        self.date = _today(self)
        self.speak_dialog("say_3", {"date": self.date})

    @intent_handler("what_time_is_it.intent")
    def handle_what_time_is_it(self, message):
        self.time = _date_words(self, "time")
        self.speak_dialog("say_4", {"time": self.time})

    def _every_day(self, message=None):
        if now_local().weekday() > 4:   # Saturday or Sunday
            return
        if self.settings.get("say_the_date"):
            self.date = _today(self)
            self.speak_dialog("say_1", {"date": self.date})
        else:
            self.speak_dialog("say_2")
