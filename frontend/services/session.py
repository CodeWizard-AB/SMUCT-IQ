# session.py: remembers who is logged in while the app is open.

access_token = None   # sent with every request that needs a login
refresh_token = None  # used to get a new access token when the old one expires
user = None           # {"name": ..., "email": ..., "role": "student" or "teacher"}


def clear():  # forget everything (log out)
    global access_token, refresh_token, user
    access_token = refresh_token = user = None
