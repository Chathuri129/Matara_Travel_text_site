
import pytest
from unittest.mock import patch
import tkinter as tk
from app import App

# Fixture to create an instance of the app
@pytest.fixture
def app():
    app = App()
    app.withdraw()  # Hide the main window during tests
    yield app
    app.destroy()

# Comprehensive UI test
@patch('tkinter.messagebox.showinfo')
@patch('tkinter.filedialog.askopenfilename', return_value='dummy_data.csv')
def test_app_ui_flow(mock_askopenfilename, mock_showinfo, app, xvfb):
    # Start with the login view
    app.show_login()

    # Simulate user input and login
    app.login_view.ent_user.insert(0, "admin")
    app.login_view.ent_pass.insert(0, "admin123")
    app.login_view.do_login()

    # Wait for the dashboard to appear
    app.update()

    # Check that the dashboard is visible
    assert app.dashboard_view.winfo_exists()

    # Load data
    app.dashboard_view.load_data()
    app.update()

    # Check that the data is loaded
    assert len(app.dashboard_view.data_service.cleaned_data) == 10
    assert len(app.dashboard_view.tree.get_children()) == 10

    # Filter the data
    app.dashboard_view.search_var.set("Hobbit")
    app.update()

    # Check that the grid is filtered
    assert len(app.dashboard_view.tree.get_children()) == 1

    # Switch views and check that the chart is rendered
    for view in ["trends", "isbn", "stacked", "authors", "languages", "publishers"]:
        app.dashboard_view.switch_view(view)
        app.update()
        # A simple check to see if a chart was created
        assert len(app.dashboard_view.tab_viz.winfo_children()) > 0

    # Logout and check that the login view is shown again
    app.dashboard_view.logout_cb()
    app.update()

    assert app.login_view.winfo_exists()
