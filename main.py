"""
Winding Logger - mobile version (Kivy)
=======================================

Two screens:
  1. ListScreen  - search box + list of saved reports. Tap a report to open it.
  2. FormScreen  - New report / Edit report, with Save, Update and Delete.

PyQt5 -> Kivy quick map (so you can read this file):
  QApplication + exec_()      ->  class WindingApp(App) + WindingApp().run()
  QWidget window              ->  Screen (one per page), ScreenManager switches pages
  QLineEdit                   ->  TextInput(multiline=False)
  QPlainTextEdit              ->  TextInput(multiline=True)
  QComboBox                   ->  Spinner   (wrapped in our ChoiceField class)
  QSpinBox                    ->  TextInput(input_filter="int")
  QPushButton.clicked.connect ->  Button(on_release=function)
  QMessageBox                 ->  Popup     (see show_message / ask_confirm)
  QVBoxLayout / QHBoxLayout   ->  BoxLayout(orientation="vertical" / "horizontal")
  setVisible(False)           ->  remove_widget()  (add_widget() to show again)
  global editing_id           ->  self.editing_id  (lives inside the FormScreen class)
"""

import os
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

import database

# ---------------------------------------------------------------- constants
ROW_HEIGHT = dp(46)

GREEN = (0.18, 0.49, 0.20, 1)
BLUE = (0.11, 0.42, 0.77, 1)
RED = (0.78, 0.16, 0.16, 1)
GREY = (0.35, 0.35, 0.35, 1)

MOTOR_CATEGORIES = ["Ceiling Fan", "Table / Pedestal Fan", "Cooler Motor",
                    "Submersible Pump", "Monoblock Pump", "Industrial Motor"]
MOTOR_TYPES = ["220 Volt 1 Phase", "415 Volt 3 Phase", "220 Volt 3 Phase"]
MOTOR_MAKES = ["Crompton", "Havells", "Kirloskar", "L&T", "Usha"]
MOTOR_RATINGS = ["0.25 HP (0.18 kW)", "0.33 HP (0.25 kW)", "0.5 HP (0.37 kW)",
                 "0.75 HP (0.55 kW)", "1 HP (0.75 kW)", "1.5 HP (1.1 kW)",
                 "2 HP (1.5 kW)", "3 HP (2.2 kW)", "4 HP (3 kW)",
                 "5 HP / 5.5 HP (4 kW)", "7.5 HP (5.5 kW)", "10 HP (7.5 kW)",
                 "15 HP (11 kW)", "20 HP (15 kW)", "25 HP (18.5 kW)",
                 "30 HP (22 kW)", "40 HP (30 kW)", "50 HP (37 kW)",
                 "60 HP (45 kW)", "75 HP (55 kW)", "100 HP (75 kW)"]
MOTOR_SLOTS = ["12 slots", "18 slots", "24 slots", "36 slots",
               "48 slots", "54 slots", "60 slots", "72 slots"]
CAPACITOR_RATINGS = ["2.5mfd", "3mfd", "4mfd"]
WIRE_GAUGES = ["16 SWG: 1.626 mm", "17 SWG: 1.422 mm", "18 SWG: 1.219 mm",
               "19 SWG: 1.016 mm", "20 SWG: 0.914 mm", "21 SWG: 0.813 mm",
               "22 SWG: 0.711 mm", "23 SWG: 0.610 mm", "24 SWG: 0.559 mm"]


# ---------------------------------------------------------------- small helpers
def colored_button(text, color, on_release, **kwargs):
    """A button with a flat colour (like your QSS styles)."""
    button = Button(text=text, background_normal="", background_color=color,
                    bold=True, font_size=sp(16), on_release=on_release, **kwargs)
    return button


def field_label(text):
    """A small left-aligned label shown ABOVE each input (phones are narrow)."""
    label = Label(text=text, size_hint_y=None, height=dp(24), font_size=sp(14),
                  halign="left", valign="bottom", color=(0.8, 0.8, 0.8, 1))
    label.bind(size=lambda lbl, size: setattr(lbl, "text_size", size))
    return label


def text_box(hint="", input_filter=None, input_type="text", multiline=False):
    height = dp(100) if multiline else ROW_HEIGHT
    return TextInput(hint_text=hint, multiline=multiline, write_tab=False,
                     input_filter=input_filter, input_type=input_type,
                     size_hint_y=None, height=height, font_size=sp(16))


def show_message(title, text):
    """Like QMessageBox.information / warning."""
    content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
    message = Label(text=text, halign="center", valign="middle", font_size=sp(16))
    message.bind(size=lambda lbl, size: setattr(lbl, "text_size", size))
    popup = Popup(title=title, content=content, size_hint=(0.9, None),
                  height=dp(230), auto_dismiss=True)
    content.add_widget(message)
    content.add_widget(colored_button("OK", BLUE, lambda *_: popup.dismiss(),
                                      size_hint_y=None, height=ROW_HEIGHT))
    popup.open()


def ask_confirm(title, text, on_yes):
    """Like QMessageBox.question. on_yes() runs ONLY if the user taps Yes."""
    content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
    message = Label(text=text, halign="center", valign="middle", font_size=sp(16))
    message.bind(size=lambda lbl, size: setattr(lbl, "text_size", size))
    popup = Popup(title=title, content=content, size_hint=(0.9, None),
                  height=dp(260), auto_dismiss=False)

    def yes(*_):
        popup.dismiss()
        on_yes()

    buttons = BoxLayout(size_hint_y=None, height=ROW_HEIGHT, spacing=dp(10))
    # "No" is on the left and grey: the safe choice is the easy one.
    buttons.add_widget(colored_button("No", GREY, lambda *_: popup.dismiss()))
    buttons.add_widget(colored_button("Yes, delete", RED, yes))
    content.add_widget(message)
    content.add_widget(buttons)
    popup.open()


def int_or_none(text):
    """'45' -> 45,  '' -> None  (same idea as turns.value() or None)."""
    text = text.strip()
    return int(text) if text else None


def float_or_none(text):
    text = text.strip()
    try:
        return float(text) if text else None
    except ValueError:          # e.g. someone typed just "."
        return None


def show_number(value):
    """None -> '',  450.0 -> '450',  12.5 -> '12.5'  (for putting back in a box)."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


# ---------------------------------------------------------------- ChoiceField
class ChoiceField(BoxLayout):
    """
    A dropdown (Spinner). If allow_custom=True there is an extra choice
    "Other (type below)"; picking it shows a text box for a new value.
    This replaces QComboBox.setEditable(True), which Kivy doesn't have.

    get_value() / set_value() / reset() work like your set_combo() helper.
    """
    OTHER = "Other (type below)"

    def __init__(self, values, allow_custom=False, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None,
                         spacing=dp(4), **kwargs)
        self.values = list(values)
        self.allow_custom = allow_custom
        self.spinner = Spinner(text=self.values[0], values=self._spinner_values(),
                               size_hint_y=None, height=ROW_HEIGHT, font_size=sp(16))
        self.custom = text_box("Type here")
        self.add_widget(self.spinner)
        self.spinner.bind(text=self._on_choice)
        self.bind(minimum_height=self.setter("height"))

    def _spinner_values(self):
        return self.values + ([self.OTHER] if self.allow_custom else [])

    def _on_choice(self, spinner, text):
        wants_custom = (text == self.OTHER)
        if wants_custom and self.custom.parent is None:
            self.add_widget(self.custom)
        elif not wants_custom and self.custom.parent is not None:
            self.remove_widget(self.custom)

    def get_value(self):
        if self.spinner.text == self.OTHER:
            return self.custom.text.strip()
        return self.spinner.text

    def set_value(self, value):
        if not value:
            self.reset()
            return
        if value in self.values:
            self.spinner.text = value
        elif self.allow_custom:
            self.spinner.text = self.OTHER
            self.custom.text = value
        else:
            # An old value that is no longer in the list: add it so it isn't lost.
            self.values.append(value)
            self.spinner.values = self._spinner_values()
            self.spinner.text = value

    def reset(self):
        self.spinner.text = self.values[0]
        self.custom.text = ""


# ---------------------------------------------------------------- List screen
class ListScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._search_event = None

        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))

        # Top bar: title + New button
        top = BoxLayout(size_hint_y=None, height=ROW_HEIGHT, spacing=dp(8))
        top.add_widget(Label(text="[b]Winding Logger[/b]", markup=True,
                             font_size=sp(20), halign="left", valign="middle",
                             size_hint_x=0.65))
        top.add_widget(colored_button("+ New", GREEN, self.new_report,
                                      size_hint_x=0.35))
        root.add_widget(top)

        # Search row
        search_row = BoxLayout(size_hint_y=None, height=ROW_HEIGHT, spacing=dp(8))
        self.search_box = text_box("Search name, phone, make, notes...")
        self.search_box.size_hint_x = 0.75
        self.search_box.bind(text=self.on_search_text)
        self.search_box.bind(on_text_validate=lambda *_: self.refresh())
        search_row.add_widget(self.search_box)
        search_row.add_widget(colored_button("Clear", GREY, self.clear_search,
                                             size_hint_x=0.25))
        root.add_widget(search_row)

        self.count_label = Label(text="", size_hint_y=None, height=dp(22),
                                 font_size=sp(13), color=(0.7, 0.7, 0.7, 1))
        root.add_widget(self.count_label)

        # The list of reports (scrollable)
        scroll = ScrollView()
        self.results = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
        self.results.bind(minimum_height=self.results.setter("height"))
        scroll.add_widget(self.results)
        root.add_widget(scroll)

        self.add_widget(root)

    # Runs every time this screen is shown (like your currentChanged refresh idea).
    def on_pre_enter(self, *args):
        self.refresh()

    def on_search_text(self, instance, text):
        # Search while typing, but wait 0.3 s after the last key press,
        # so we don't run the database 10 times while someone types a name.
        if self._search_event is not None:
            self._search_event.cancel()
        self._search_event = Clock.schedule_once(lambda dt: self.refresh(), 0.3)

    def clear_search(self, *args):
        self.search_box.text = ""
        self.refresh()

    def refresh(self):
        term = self.search_box.text.strip()
        rows = database.search_reports(term) if term else database.get_all_reports()

        self.results.clear_widgets()
        for row in rows:
            self.results.add_widget(self.make_row_button(row))

        if term:
            self.count_label.text = f"{len(rows)} report(s) found for '{term}'"
        else:
            self.count_label.text = f"{len(rows)} report(s)"

    def make_row_button(self, row):
        line1 = f"[b]#{row['id']}  {row['customer_name']}[/b]    {row['report_date'] or ''}"
        details = [row["motor_category"], row["motor_type"],
                   row["motor_make"], row["motor_rating"]]
        line2 = "  |  ".join(d for d in details if d)
        if row["charges"]:
            line2 += f"  |  Rs {show_number(row['charges'])}"

        button = Button(text=f"{line1}\n{line2}", markup=True, font_size=sp(15),
                        halign="left", valign="middle", size_hint_y=None,
                        height=dp(68), background_normal="",
                        background_color=(0.2, 0.2, 0.22, 1))
        button.bind(size=lambda btn, size: setattr(
            btn, "text_size", (size[0] - dp(20), None)))
        report_id = row["id"]
        button.bind(on_release=lambda *_: self.open_report(report_id))
        return button

    def new_report(self, *args):
        form = self.manager.get_screen("form")
        form.set_new_mode()
        self.manager.transition = SlideTransition(direction="left")
        self.manager.current = "form"

    def open_report(self, report_id):
        form = self.manager.get_screen("form")
        if form.load_report(report_id):
            self.manager.transition = SlideTransition(direction="left")
            self.manager.current = "form"
        else:
            show_message("Not found", f"Report #{report_id} no longer exists.")
            self.refresh()


# ---------------------------------------------------------------- Form screen
class FormScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.editing_id = None          # None = new mode, a number = editing that report

        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))

        # Top bar: Back + title
        top = BoxLayout(size_hint_y=None, height=ROW_HEIGHT, spacing=dp(8))
        top.add_widget(colored_button("< Back", GREY, self.go_back, size_hint_x=0.3))
        self.title_label = Label(text="New Report", bold=True, font_size=sp(18))
        top.add_widget(self.title_label)
        root.add_widget(top)

        # ---- the form (scrollable, because it is longer than a phone screen)
        scroll = ScrollView()
        form = GridLayout(cols=1, spacing=dp(4), size_hint_y=None,
                          padding=(0, 0, 0, dp(20)))
        form.bind(minimum_height=form.setter("height"))

        def add(label_text, widget):
            form.add_widget(field_label(label_text))
            form.add_widget(widget)

        self.customer_name = text_box("ie. Ramesh Kumar")
        add("Customer Name *", self.customer_name)

        self.customer_phone = text_box("10 digit mobile", input_filter="int",
                                       input_type="tel")
        self.customer_phone.bind(text=self.limit_phone_length)
        add("Customer Phone", self.customer_phone)

        self.motor_category = ChoiceField(MOTOR_CATEGORIES, allow_custom=True)
        add("Motor Category", self.motor_category)

        self.motor_type = ChoiceField(MOTOR_TYPES)
        self.motor_type.spinner.bind(text=self.update_phase_fields)
        add("Motor Type", self.motor_type)

        self.motor_make = ChoiceField(MOTOR_MAKES, allow_custom=True)
        add("Motor Make", self.motor_make)

        self.motor_rating = ChoiceField(MOTOR_RATINGS)
        add("Motor Rating", self.motor_rating)

        self.motor_slots = ChoiceField(MOTOR_SLOTS)
        add("Motor Slots", self.motor_slots)

        self.slot_size = text_box("ie. 8 x 25 mm")
        add("Slot Size", self.slot_size)

        self.core_length = text_box("ie. 18 inch")
        add("Core Length", self.core_length)

        self.turns = text_box("Turns per coil", input_filter="int", input_type="number")
        add("Turns per Coil", self.turns)

        self.wire_gauge = ChoiceField(WIRE_GAUGES)
        add("Wire Gauge", self.wire_gauge)

        # ---- 1-phase section: a separate box we can add / remove as one piece
        self.single_box = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.single_box.bind(minimum_height=self.single_box.setter("height"))

        def add_single(label_text, widget):
            self.single_box.add_widget(field_label(label_text))
            self.single_box.add_widget(widget)

        self.single_box.add_widget(Label(text="[b]1 Phase Details[/b]", markup=True,
                                         size_hint_y=None, height=dp(34),
                                         color=(1, 0.75, 0.3, 1)))
        self.starting_coils = text_box("Number of starting coils",
                                       input_filter="int", input_type="number")
        add_single("Starting Coils", self.starting_coils)
        self.running_coils = text_box("Number of running coils",
                                      input_filter="int", input_type="number")
        add_single("Running Coils", self.running_coils)
        self.starting_wire_gauge = ChoiceField(WIRE_GAUGES)
        add_single("Starting Wire Gauge", self.starting_wire_gauge)
        self.running_wire_gauge = ChoiceField(WIRE_GAUGES)
        add_single("Running Wire Gauge", self.running_wire_gauge)
        self.capacitor = ChoiceField(CAPACITOR_RATINGS, allow_custom=True)
        add_single("Capacitor Rating", self.capacitor)

        # The holder stays in the form; the single_box goes in or out of it.
        self.single_holder = BoxLayout(orientation="vertical", size_hint_y=None)
        self.single_holder.bind(minimum_height=self.single_holder.setter("height"))
        form.add_widget(self.single_holder)

        self.charges = text_box("Amount in Rs", input_filter="float",
                                input_type="number")
        add("Charges (Rs)", self.charges)

        self.notes = text_box("Bearing changed, collect on Monday...", multiline=True)
        add("Notes", self.notes)

        scroll.add_widget(form)
        root.add_widget(scroll)

        # ---- bottom buttons
        self.button_bar = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        self.save_button = colored_button("Save Report", GREEN, self.save)
        self.delete_button = colored_button("Delete", RED, self.delete,
                                            size_hint_x=0.4)
        self.button_bar.add_widget(self.save_button)
        root.add_widget(self.button_bar)

        self.add_widget(root)
        self.update_phase_fields()      # set the correct starting state ("first scan")

    # ------------------------------------------------ small behaviours
    def limit_phone_length(self, instance, text):
        if len(text) > 10:
            instance.text = text[:10]

    def is_single_phase(self):
        return "1 phase" in self.motor_type.get_value().lower()

    def update_phase_fields(self, *args):
        showing = self.single_box.parent is not None
        if self.is_single_phase() and not showing:
            self.single_holder.add_widget(self.single_box)
        elif not self.is_single_phase() and showing:
            self.single_holder.remove_widget(self.single_box)

    # ------------------------------------------------ modes
    def set_new_mode(self):
        self.editing_id = None
        self.title_label.text = "New Report"
        self.save_button.text = "Save Report"
        if self.delete_button.parent is not None:
            self.button_bar.remove_widget(self.delete_button)
        self.clear_form()

    def set_edit_mode(self, report_id):
        self.editing_id = report_id
        self.title_label.text = f"Report #{report_id}"
        self.save_button.text = f"Update #{report_id}"
        if self.delete_button.parent is None:
            self.button_bar.add_widget(self.delete_button)

    def clear_form(self):
        for box in (self.customer_name, self.customer_phone, self.slot_size,
                    self.core_length, self.turns, self.starting_coils,
                    self.running_coils, self.charges, self.notes):
            box.text = ""
        for choice in (self.motor_category, self.motor_type, self.motor_make,
                       self.motor_rating, self.motor_slots, self.wire_gauge,
                       self.starting_wire_gauge, self.running_wire_gauge,
                       self.capacitor):
            choice.reset()

    def load_report(self, report_id):
        """Fill the form from the database. Returns False if the report is gone."""
        row = database.get_report(report_id)
        if row is None:
            return False

        self.clear_form()
        self.customer_name.text = row["customer_name"] or ""
        self.customer_phone.text = row["customer_phone"] or ""
        self.motor_category.set_value(row["motor_category"])
        self.motor_type.set_value(row["motor_type"])
        self.motor_make.set_value(row["motor_make"])
        self.motor_rating.set_value(row["motor_rating"])
        self.motor_slots.set_value(row["motor_slots"])
        self.slot_size.text = row["slot_size"] or ""
        self.core_length.text = row["core_length"] or ""
        self.turns.text = show_number(row["turns"])
        self.wire_gauge.set_value(row["wire_gauge"])
        self.starting_coils.text = show_number(row["starting_coils"])
        self.running_coils.text = show_number(row["running_coils"])
        self.starting_wire_gauge.set_value(row["starting_wire_gauge"])
        self.running_wire_gauge.set_value(row["running_wire_gauge"])
        self.capacitor.set_value(row["capacitor"])
        self.charges.text = show_number(row["charges"])
        self.notes.text = row["notes"] or ""

        self.set_edit_mode(report_id)
        return True

    # ------------------------------------------------ actions
    def collect_data(self):
        single = self.is_single_phase()
        return {
            "report_date":         datetime.now().strftime("%Y-%m-%d"),
            "customer_name":       self.customer_name.text.strip(),
            "customer_phone":      self.customer_phone.text.strip(),
            "motor_category":      self.motor_category.get_value(),
            "motor_type":          self.motor_type.get_value(),
            "motor_make":          self.motor_make.get_value(),
            "motor_rating":        self.motor_rating.get_value(),
            "motor_slots":         self.motor_slots.get_value(),
            "slot_size":           self.slot_size.text.strip(),
            "core_length":         self.core_length.text.strip(),
            "turns":               int_or_none(self.turns.text),
            "wire_gauge":          self.wire_gauge.get_value(),
            # Hidden does not mean empty: only save 1-phase data for 1-phase motors.
            "capacitor":           self.capacitor.get_value() if single else None,
            "starting_coils":      int_or_none(self.starting_coils.text) if single else None,
            "running_coils":       int_or_none(self.running_coils.text) if single else None,
            "starting_wire_gauge": self.starting_wire_gauge.get_value() if single else None,
            "running_wire_gauge":  self.running_wire_gauge.get_value() if single else None,
            "charges":             float_or_none(self.charges.text),
            "notes":               self.notes.text.strip(),
        }

    def save(self, *args):
        data = self.collect_data()
        name = data["customer_name"]
        if name == "":
            show_message("Missing data", "Customer name should not be blank.")
            return

        if self.editing_id is None:
            new_id = database.save_report(data)
            show_message("Saved", f"Report #{new_id} saved for {name}.")
        else:
            changed = database.update_report(self.editing_id, data)
            if changed == 0:
                show_message("Not updated",
                             f"Report #{self.editing_id} was not found.\n"
                             "It may have been deleted.")
            else:
                show_message("Updated", f"Report #{self.editing_id} updated for {name}.")

        self.set_new_mode()
        self.go_back()

    def delete(self, *args):
        if self.editing_id is None:
            return
        report_id = self.editing_id
        name = self.customer_name.text.strip()

        def really_delete():
            database.delete_report(report_id)
            self.set_new_mode()
            self.go_back()

        ask_confirm("Delete report?",
                    f"Delete report #{report_id} for {name}?\n\nThis cannot be undone.",
                    really_delete)

    def go_back(self, *args):
        self.manager.transition = SlideTransition(direction="right")
        self.manager.current = "list"


# ---------------------------------------------------------------- the App
class WindingApp(App):
    title = "Winding Logger"

    def build(self):
        # On Android the app folder is read-only, so the database goes in the
        # app's private data folder. On your PC this is a folder in your user profile.
        db_path = os.path.join(self.user_data_dir, "winding.db")
        database.init_db(db_path)
        print("Database file:", db_path)

        # Keep the text box you are typing in visible above the phone keyboard.
        Window.softinput_mode = "below_target"
        # Android "Back" key: go back to the list instead of closing the app.
        Window.bind(on_keyboard=self.on_key)

        self.screens = ScreenManager()
        list_screen = ListScreen(name="list")
        self.screens.add_widget(list_screen)
        self.screens.add_widget(FormScreen(name="form"))
        list_screen.refresh()           # show saved reports as soon as the app opens
        return self.screens

    def on_key(self, window, key, *args):
        if key == 27 and self.screens.current == "form":     # 27 = Back / Esc
            self.screens.get_screen("form").go_back()
            return True       # True = "I handled it, don't close the app"
        return False


if __name__ == "__main__":
    WindingApp().run()
