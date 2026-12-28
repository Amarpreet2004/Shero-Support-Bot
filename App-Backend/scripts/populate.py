"""Comment out the table imports you do not want to run."""
from ingest import (
    import_users, import_orders, import_conversations, import_messages,
    import_tickets, import_user_sessions,
)


def main():
    # Keep users and orders before conversations, messages, and tickets.
    print("Users:", import_users())
    print("Orders:", import_orders())
    print("Conversations:", import_conversations())
    print("Messages:", import_messages())
    print("Tickets:", import_tickets())
    print("User sessions:", import_user_sessions())


if __name__ == "__main__":
    main()
