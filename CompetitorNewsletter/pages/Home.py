"""
pages/Home.py
===============
Thin navigation wrapper. All Home page logic lives in app.py's
render_home() so there is exactly ONE implementation (no duplicated
code) whether the user lands on app.py directly or clicks "Home" in the
sidebar's multipage navigation.
"""
from app import render_home

render_home()
