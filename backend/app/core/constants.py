ROLES = ("Admin", "ClientHead", "DeptHead")
CLIENT_STATUS = ("Pending", "Active", "Denied", "Suspended")
ROUTING_STATUS = ("Sent", "General", "Failed")
ANALYSIS_STATUS = ("Pending", "Done", "Failed", "Skipped")
SENTIMENTS = ("Positive", "Negative", "Neutral")
INVITE_STATUS = ("Pending", "Accepted", "Expired", "Revoked")
JOB_STATUS = ("Queued", "Running", "Done", "Failed", "Cancelled")
NOTIFY_TYPES = (
    "ImportantMail",
    "NegativeMail",
    "RequestPending",
    "AccessDecision",
    "Invite",
    "SystemError",
    "JobDone",
    "ContactMessage",
)

# Spelling matters: React and the API use exactly these words.
DEFAULT_LEVELS = [
    {
        "name": "Important",
        "rank_order": 1,
        "color": "#EF4444",
        "notify": True,
        "description": "Mails that need action today: payments, legal notices, big orders, urgent problems.",
    },
    {
        "name": "Medium Important",
        "rank_order": 2,
        "color": "#F59E0B",
        "notify": False,
        "description": "Normal business mails that need a reply within a few days.",
    },
    {
        "name": "Not So Useful",
        "rank_order": 3,
        "color": "#9CA3AF",
        "notify": False,
        "is_default": True,
        "description": "Newsletters, promotions, automatic notifications and anything that needs no action.",
    },
]
