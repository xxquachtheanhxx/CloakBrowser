"""Lightweight tests for the optional PyQt6 profile GUI module."""


def test_profile_gui_exports_run_function():
    import cloakbrowser.profile_gui as profile_gui

    assert hasattr(profile_gui, "run_profile_gui")
    assert callable(profile_gui.run_profile_gui)


def test_profile_gui_lazy_export():
    import cloakbrowser

    assert "run_profile_gui" in cloakbrowser.__all__


def test_profile_gui_exposes_manager_when_pyqt_available():
    import cloakbrowser.profile_gui as profile_gui

    assert hasattr(profile_gui, "ProfileManagerApp")
