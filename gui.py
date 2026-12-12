"""ProXgress desktop app (step 8). Run from the ProXgress folder:   python gui.py

THE BIG PICTURE
    main.py (the terminal app) runs TOP TO BOTTOM: ask a question, wait, answer, repeat.
    A GUI is EVENT-DRIVEN: it draws the screen, then waits. When you click something, Flet
    calls the function you attached to it (its "handler"), e.g.

        ft.IconButton(icon=ft.Icons.DARK_MODE, on_click=self.toggle_theme)

    No brackets after self.toggle_theme: you're handing Flet the method, not calling it.
    Flet calls it later, on each click, passing an event object (e) describing the click.

    Every handler follows the same three steps:
        1. change some data         (self.project, page.theme_mode, ...)
        2. change some controls     (a button's icon, the content area, ...)
        3. self.page.update()       (send the changes to the screen; until then nothing redraws)

HOW THIS FILE IS LAID OUT
    One class, ProXgressApp. It keeps the app's state on self (the page, the open project),
    so every handler can reach it. The layout:

        +-----------+------------------------------------------+
        | ProXgress |                                          |
        | Projects  |   self.content: whichever page is shown  |
        | Dashboard |   (show_projects, show_dashboard, ...)   |
        | Items     |                                          |
        |   [moon]  |                                          |
        +-----------+------------------------------------------+
         self.rail (NavigationRail)

    Your models.py, storage.py and ui.py are used exactly as they are: the GUI is just a
    different way to show them, like main.py is.

STEP 8a: you write toggle_theme, project_tile and open_project (marked below).
    Checks: python check_gui.py    (no window opens; it uses a fake page)
    Run the real app: python gui.py
"""

import flet as ft

from proxgress import storage, theme, ui
from proxgress.models import Project


class ProXgressApp:
    def __init__(self, page, folder=storage.DATA_DIR):
        self.page = page
        self.folder = folder
        self.project = None

        page.title = "ProXgress"
        page.theme = theme.light_theme()
        page.dark_theme = theme.dark_theme()
        page.theme_mode = ft.ThemeMode.LIGHT
        page.padding = 0

        self.theme_button = ft.IconButton(icon=ft.Icons.DARK_MODE, tooltip="Dark mode",
                                          on_click=self.toggle_theme)
        self.rail = ft.NavigationRail(
            selected_index=0,
            label_type=ft.NavigationRailLabelType.ALL,
            leading=ft.Container(theme.logo(), padding=ft.Padding.only(top=16, bottom=8)),
            trailing=self.theme_button,
            destinations=[
                ft.NavigationRailDestination(icon=ft.Icons.FOLDER_OUTLINED, selected_icon=ft.Icons.FOLDER,
                                             label="Projects"),
                ft.NavigationRailDestination(icon=ft.Icons.SPEED_OUTLINED, selected_icon=ft.Icons.SPEED,
                                             label="Dashboard"),
                ft.NavigationRailDestination(icon=ft.Icons.LIST_ALT_OUTLINED, selected_icon=ft.Icons.LIST_ALT,
                                             label="Items"),
            ],
            on_change=self.on_nav_change,
        )
        self.content = ft.Container(expand=True, padding=24)
        page.add(ft.Row([self.rail, ft.VerticalDivider(width=1), self.content], expand=True))
        self.show_projects()

    def set_content(self, *controls):
        self.content.content = ft.Column(list(controls), spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)
        self.page.update()

    def on_nav_change(self, e):
        pages = [self.show_projects, self.show_dashboard, self.show_items]
        pages[self.rail.selected_index]()

    def toggle_theme(self, e):
        """STEP 8a. The handler for the moon/sun button. Flip between light and dark:

            light now -> page.theme_mode = ft.ThemeMode.DARK,  button icon ft.Icons.LIGHT_MODE,
                         tooltip "Light mode"   (the button shows what a click will switch TO)
            dark now  -> page.theme_mode = ft.ThemeMode.LIGHT, button icon ft.Icons.DARK_MODE,
                         tooltip "Dark mode"
        Then self.page.update().  The button is self.theme_button (.icon and .tooltip).
        """
        if self.page.theme_mode == ft.ThemeMode.LIGHT:
            self.page.theme_mode = ft.ThemeMode.DARK
            self.theme_button.icon = ft.Icons.LIGHT_MODE
            self.theme_button.tooltip = "Light mode"
        else:
            self.page.theme_mode = ft.ThemeMode.LIGHT
            self.theme_button.icon = ft.Icons.DARK_MODE
            self.theme_button.tooltip = "Dark mode"

        self.page.update()


    # ---------- Projects page ----------
    def show_projects(self):
        names = storage.list_projects(self.folder)
        header = ft.Row([ft.Text("Projects", size=28, weight=ft.FontWeight.BOLD),
                         ft.FilledButton("New project", icon=ft.Icons.ADD, on_click=self.new_project_dialog)],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        if not names:
            self.set_content(header, ft.Text("No projects yet. Click New project to start one."))
            return
        self.set_content(header, *[self.project_tile(name) for name in names])

    def project_tile(self, name):
        """STEP 8a. Return one clickable row for the Projects page:

            ft.Card(content=ft.ListTile(
                leading=ft.Icon(ft.Icons.FOLDER),
                title=ft.Text(name, weight=ft.FontWeight.BOLD),
                trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
                on_click=...,
            ))

        on_click needs a function that takes the event (e) and opens THIS project. A lambda
        makes a tiny one-line function right where you need it:
            lambda e: self.open_project(name)
        (on_click=self.open_project wouldn't work: Flet would pass it the event, not the name.)
        """
        return ft.Card(content=ft.ListTile(
            leading=ft.Icon(ft.Icons.FOLDER),
            title=ft.Text(name, weight=ft.FontWeight.BOLD),
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
            on_click=lambda e: self.open_project(name)
        ))

    def open_project(self, name):
        """STEP 8a. Load the project called name into self.project, then show its dashboard:
            - storage.load_project(name, self.folder)    (pass the folder: the checks use a test one)
            - highlight "Dashboard" in the rail: self.rail.selected_index = 1
            - self.show_dashboard()    (it calls page.update() for you)
        """
        self.project = storage.load_project(name, self.folder)
        self.rail.selected_index = 1
        self.show_dashboard()


    def new_project_dialog(self, e):
        name_field = ft.TextField(label="Project name", autofocus=True)

        def create(e):
            name = name_field.value.strip()
            if not name:
                name_field.error = "Name can't be blank"
                self.page.update()
                return
            if name in storage.list_projects(self.folder):
                name_field.error = f"{name} already exists"
                self.page.update()
                return
            storage.save_project(Project(name), self.folder)
            self.page.pop_dialog()
            self.open_project(name)

        name_field.on_submit = create
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("New project"),
            content=name_field,
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Create", on_click=create)],
        ))

    # ---------- Dashboard and Items (steps 8b and 8c) ----------
    def no_project(self, title):
        self.set_content(ft.Text(title, size=28, weight=ft.FontWeight.BOLD),
                         ft.Text("Open a project first."),
                         ft.OutlinedButton("Go to Projects", icon=ft.Icons.FOLDER, on_click=lambda e: self.go_to(0)))

    def go_to(self, index):
        self.rail.selected_index = index
        self.on_nav_change(None)

    def show_dashboard(self):
        if self.project is None:
            self.no_project("Dashboard")
            return
        percent = self.project.progress()
        self.set_content(
            ft.Text(self.project.name, size=28, weight=ft.FontWeight.BOLD),
            ft.Text(ui.project_summary(self.project)),
            ft.ProgressBar(value=percent / 100, color=theme.status_color(percent), bar_height=10,
                           border_radius=5),
            ft.Text("The full dashboard is coming in step 8b.", italic=True),
        )

    def show_items(self):
        if self.project is None:
            self.no_project("Items")
            return
        self.set_content(ft.Text("Items", size=28, weight=ft.FontWeight.BOLD),
                         ft.Text("The item list is coming in step 8c.", italic=True))


def main(page):
    ProXgressApp(page)


if __name__ == "__main__":
    ft.run(main)
