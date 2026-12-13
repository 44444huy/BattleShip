#include <string.h>
#include "server.h"

static void handle_credentials(struct Server *s, int ci, int argc, char **argv)
{
    struct Client *c = &s->clients[ci];
    if (c->logged_in)
    {
        emit_error(s, ci, ERR_ALREADY_LOGGED_IN, NULL);
        return;
    }
    if (argc != 3 || !valid_username(argv[1]) || !valid_password(argv[2]))
    {
        emit_error(s, ci, ERR_CREDENTIAL_FORMAT, NULL);
        return;
    }
    if (!strcmp(argv[0], REQ_REGISTER))
    {
        int result = register_account(s->db, argv[1], argv[2]);
        if (result == 1)
        {
            emit(s, ci, MSG_REGISTER_OK);
        }
        else
        {
            emit_error(s, ci, result == 0 ? ERR_USERNAME_TAKEN : ERR_STORAGE, NULL);
        }
    }
    else
    {
        if (find_online_client(s, argv[1]) != -1)
        {
            emit_error(s, ci, ERR_ACCOUNT_ONLINE, NULL);
            return;
        }
        struct Account account;
        int result = authenticate_account(s->db, argv[1], argv[2], &account);
        if (result == 1)
        {
            c->account = account;
            c->logged_in = 1;
            emit(s, ci, MSG_LOGIN_OK " %s", account.username);
        }
        else
        {
            emit_error(s, ci, result == 0 ? ERR_BAD_CREDENTIALS : ERR_STORAGE, NULL);
        }
    }
}

void process_message(struct Server *s, int ci, const char *message)
{
    /* Includes calls from a coalesced TCP read: deadlines win at the boundary. */
    process_deadlines(s);
    struct Client *c = &s->clients[ci];
    if (c->closing || c->failed)
    {
        return;
    }
    char copy[MESSAGE_SIZE];
    if (strlen(message) >= sizeof(copy))
    {
        emit_error(s, ci, ERR_INVALID_MESSAGE, "Message too long");
        return;
    }
    strcpy(copy, message);
    char *argv[32], *save = NULL;
    int argc = 0;
    for (char *word = strtok_r(copy, " \t", &save); word; word = strtok_r(NULL, " \t", &save))
    {
        if (argc == 32)
        {
            emit_error(s, ci, ERR_BAD_ARGUMENTS, "Too many arguments");
            return;
        }
        argv[argc++] = word;
    }
    if (!argc || strlen(argv[0]) > 31)
    {
        emit_error(s, ci, ERR_UNKNOWN_COMMAND, NULL);
        return;
    }
    c->last_message_ms = server_now(s);
    const char *command = argv[0];
    if (!strcmp(command, REQ_HELLO) && argc == 1)
    {
        emit(s, ci, MSG_WELCOME);
        return;
    }
    if (!strcmp(command, REQ_PING) &&
        (argc == 1 || (argc == 2 && !strcmp(argv[1], HEARTBEAT_ARG))))
    {
        if (argc == 2)
        {
            c->heartbeat_enabled = 1;
        }
        emit(s, ci, MSG_PONG);
        return;
    }
    if (!strcmp(command, REQ_QUIT) && argc == 1)
    {
        logout_client(s, ci, "DISCONNECT");
        emit(s, ci, MSG_BYE);
        c->closing = 1;
        return;
    }
    if (!strcmp(command, REQ_REGISTER) || !strcmp(command, REQ_LOGIN))
    {
        handle_credentials(s, ci, argc, argv);
        return;
    }
    if (!c->logged_in)
    {
        emit_error(s, ci, ERR_LOGIN_REQUIRED, NULL);
        return;
    }
    if (!strcmp(command, REQ_STATS) || !strcmp(command, REQ_HISTORY) ||
        !strcmp(command, REQ_REPLAY) || !strcmp(command, REQ_LEADERBOARD))
    {
        send_query(s, ci, command, argc, argv);
        return;
    }
    if (!strcmp(command, REQ_PLACE_FLEET) || !strcmp(command, REQ_SHOOT) ||
        !strcmp(command, REQ_SHOW_BOARD) || !strcmp(command, REQ_SHOW_OPPONENT) ||
        !strcmp(command, REQ_RESIGN) || !strcmp(command, REQ_PAUSE) ||
        !strcmp(command, REQ_RESUME) || !strcmp(command, REQ_DRAW) ||
        !strcmp(command, REQ_ACCEPT_DRAW) || !strcmp(command, REQ_DECLINE_DRAW))
    {
        handle_game_command(s, ci, command, argc, argv);
        return;
    }
    handle_lobby_command(s, ci, command, argc, argv);
}
