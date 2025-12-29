import pytest
import os
from app import AuthenticationService, DataService

# Tests for AuthenticationService
def test_authentication_service():
    # Create a dummy users file
    users_file = "test_users.json"
    if os.path.exists(users_file):
        os.remove(users_file)

    auth_service = AuthenticationService(users_file=users_file)

    # Test user registration
    auth_service.register_user("test_user", "password123")
    assert "test_user" in auth_service.users
    assert auth_service.users["test_user"]["role"] == "User"

    # Test successful authentication
    assert auth_service.authenticate("test_user", "password123") is True

    # Test failed authentication
    assert auth_service.authenticate("test_user", "wrong_password") is False
    assert auth_service.authenticate("nonexistent_user", "password") is False

    # Clean up the dummy users file
    if os.path.exists(users_file):
        os.remove(users_file)

# Tests for DataService
def test_data_service():
    data_service = DataService()

    # Test loading a CSV file
    data = data_service.load_csv("dummy_data.csv")
    assert len(data) == 10
    assert data[0]["title"] == "The Hobbit"
    assert data[0]["author"] == "J.R.R. Tolkien"

    # Test KPI summary
    kpi_summary = data_service.get_kpi_summary()
    assert kpi_summary[0][0] == "Total Books"
    assert kpi_summary[0][1] == "10"

    # Test trend data
    trend_data = data_service.get_trend_data()
    assert trend_data[1937] == 1

    # Test top authors
    top_authors = data_service.get_top_authors()
    assert "J.R.R. Tolkien" in top_authors
    assert top_authors["J.R.R. Tolkien"] == 6
