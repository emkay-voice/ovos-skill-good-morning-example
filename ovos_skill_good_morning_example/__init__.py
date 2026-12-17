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


def _face_steps(skill, steps):
    """Play an expression of your own on Emkay's face: its steps one after the other (ovos.face.expression with steps)."""
    from ovos_bus_client.message import Message
    steps = [s for s in (steps or []) if s.get("name")][:20]
    if steps:
        skill.bus.emit(Message("ovos.face.expression", {"steps": steps}))


def _face_expression(skill, name, seconds):
    """An expression on Emkay's face for a moment – happy, laughing, a wink … (ovos.face.expression). Inside *Emkay does these expressions* it is one of the steps."""
    from ovos_bus_client.message import Message
    step = {"name": name, "seconds": max(0.3, min(30.0, float(seconds or 2)))}
    building = getattr(skill, "_face_steps_building", None)
    if building is not None:
        building.append(step)
    else:
        skill.bus.emit(Message("ovos.face.expression", step))


def _page_add(skill, node):
    """Put a part on the page being made – or, outside *show a page*, show it on a page of its own."""
    stack = getattr(skill, "_page_stack", None)
    if stack:
        stack[-1].append(node)
    else:
        _page_show(skill, [node])


def _page_begin(skill):
    """Start a page (or a row on it): the parts after this go on it."""
    if getattr(skill, "_page_stack", None) is None:
        skill._page_stack = []
    skill._page_stack.append([])


def _page_end(skill):
    """The parts put on the page (or the row) since _page_begin."""
    stack = getattr(skill, "_page_stack", None)
    return stack.pop() if stack else []


def _page_show(skill, nodes):
    """Show a page made of blocks on the screen (ovos-page/1, as SYSTEM_page). A tap on one of its buttons is as if its words were said."""
    import time
    from ovos_bus_client.message import Message

    def tidy(parts):
        out = []
        for n in parts:
            if n.get("type") == "row":
                n = {**n, "children": tidy(n.get("children") or [])}
            if n.get("type") == "button":
                if out and out[-1].get("type") == "buttons":
                    out[-1]["children"].append(n)
                    continue
                n = {"type": "buttons", "children": [n]}
            out.append(n)
        return out

    flat = []
    for n in nodes:
        flat += (n.get("children") or []) if n.get("type") == "row" else [n]
    skill.gui["page"] = {"format": "ovos-page/1", "align": "top", "children": tidy(nodes)}
    # for a screen that doesn't know pages: the heading and the texts
    skill.gui["title"] = next((n["text"] for n in flat if n.get("type") == "heading"), "")
    skill.gui["text"] = "\n".join(n["text"] for n in flat if n.get("type") in ("text", "big", "markdown"))
    if not getattr(skill, "_page_taps", None):
        skill._page_taps = {"words": "", "at": 0.0}

        def tapped(message):
            if message.msg_type == "gui.interaction":
                if message.data.get("namespace") != skill.skill_id or message.data.get("event") != "say":
                    return
                data = message.data.get("data") or {}
            else:
                data = message.data or {}
            words = str(data.get("utterance") or "").strip()
            last = skill._page_taps
            # the same tap can come both ways (ovos-gui and GUI-1): once is enough
            if not words or (words == last["words"] and time.monotonic() - last["at"] < 1.5):
                return
            last["words"], last["at"] = words, time.monotonic()
            skill.bus.emit(Message("recognizer_loop:utterance", {"utterances": [words], "lang": skill.lang}))

        skill.add_event(f"{skill.skill_id}.say", tapped)
        skill.add_event("gui.interaction", tapped)
    skill.gui.show_page("SYSTEM_page")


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
        _page_begin(self)
        try:
            _page_add(self, {"type": "big", "text": self.load_lang(lang=self.lang).render_dialog("page_4", {"time": self.time})})
        finally:
            _page_parts = _page_end(self)
        _page_show(self, _page_parts)

    def _every_day(self, message=None):
        if now_local().weekday() > 4:   # Saturday or Sunday
            return
        if self.settings.get("say_the_date"):
            self.date = _today(self)
            self._face_steps_building = []
            _face_expression(self, "yawning", 2)
            _face_expression(self, "happy", 2)
            _face_steps(self, self._face_steps_building)
            self._face_steps_building = None
            _page_begin(self)
            try:
                _page_add(self, {"type": "heading", "text": self.load_lang(lang=self.lang).render_dialog("page_1", None)})
                _page_add(self, {"type": "text", "text": self.load_lang(lang=self.lang).render_dialog("page_2", {"date": self.date}), "size": "large"})
            finally:
                _page_parts = _page_end(self)
            _page_show(self, _page_parts)
            self.speak_dialog("say_1", {"date": self.date})
        else:
            self._face_steps_building = []
            _face_expression(self, "yawning", 2)
            _face_expression(self, "happy", 2)
            _face_steps(self, self._face_steps_building)
            self._face_steps_building = None
            _page_begin(self)
            try:
                _page_add(self, {"type": "heading", "text": self.load_lang(lang=self.lang).render_dialog("page_3", None)})
            finally:
                _page_parts = _page_end(self)
            _page_show(self, _page_parts)
            self.speak_dialog("say_2")
