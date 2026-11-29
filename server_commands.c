#include <stdio.h>
#include <string.h>
#include "server.h"

static int available(struct Server *s, int ci)
{
    struct Client *c = &s->clients[ci];
    return c->logged_in && c->fd >= 0 && !c->closing && !c->failed && c->game_index == -1;
}

static void lists(struct Server *s, int ci, const char *command)
{
    int online = !strcmp(command, REQ_LIST_ONLINE), ready = !strcmp(command, REQ_LIST_READY);
    const char *head = online ? MSG_ONLINE_LIST : ready ? MSG_READY_LIST : MSG_CHALLENGE_LIST;
    const char *end = online ? MSG_ONLINE_LIST_END : ready ? MSG_READY_LIST_END : MSG_CHALLENGE_LIST_END;
    int count = 0;
    for (int i = 0; i < MAX_CLIENTS; ++i)
    {
        struct Client *c = &s->clients[i];
        if (c->fd >= 0 && c->logged_in && !c->failed && !c->closing &&
            (online || (ready ? c->ready : s->clients[ci].challenges_from[i])))
        {
            ++count;
        }
    }
    emit(s, ci, "%s %d", head, count);
    for (int i = 0; i < MAX_CLIENTS; ++i) {
        struct Client *c = &s->clients[i];
        if (c->fd < 0 || !c->logged_in || c->failed || c->closing) continue;
        if (online) emit(s, ci, MSG_ONLINE_PLAYER " %s %s", c->account.username, c->game_index >= 0 ? "IN_GAME" : c->ready ? "READY" : "ONLINE");
        else if (ready && c->ready) emit(s, ci, MSG_READY_PLAYER " %s", c->account.username);
        else if (!ready && s->clients[ci].challenges_from[i]) emit(s, ci, MSG_CHALLENGER " %s", c->account.username);
    }
    emit(s, ci, "%s", end);
}

static void challenge(struct Server *s, int ci, const char *command, const char *username)
{
    struct Client *c = &s->clients[ci];
    int target = find_online_client(s, username);
    if (!available(s, ci)) { emit_error(s, ci, ERR_ALREADY_IN_MATCH, NULL); return; }
    if (target < 0 || target == ci || !available(s, target)) { emit_error(s, ci, ERR_PLAYER_UNAVAILABLE, NULL); return; }
    struct Client *other = &s->clients[target];
    if (!strcmp(command, REQ_CHALLENGE)) {
        if (c->challenges_from[target] || other->challenges_from[ci]) { emit_error(s, ci, ERR_CHALLENGE_PENDING, NULL); return; }
        other->challenges_from[ci] = 1;
        c->ready = 0;
        emit(s, target, MSG_CHALLENGE_FROM " %s", c->account.username);
        emit(s, ci, MSG_CHALLENGE_SENT " %s", username);
    } else {
        if (!c->challenges_from[target]) { emit_error(s, ci, ERR_NO_CHALLENGE, NULL); return; }
        if (!strcmp(command, REQ_ACCEPT_CHALLENGE)) {
            /* Remove the accepted invitation before cancelling unrelated ones. */
            c->challenges_from[target] = 0;
            if (!start_match(s, target, ci, CHALLENGE_MATCH))
            {
                c->challenges_from[target] = 1;
            }
        }
        else
        {
            c->challenges_from[target] = 0;
            emit(s, target, MSG_CHALLENGE_DECLINED " %s", c->account.username);
            emit(s, ci, MSG_DECLINE_CHALLENGE_OK " %s", username);
        }
    }
}

static void rematch(struct Server *s, int ci, const char *command)
{
    struct Client *c = &s->clients[ci];
    int other_index = c->last_opponent_index;
    if (!available(s, ci) || other_index < 0 || !available(s, other_index) ||
        s->clients[other_index].last_opponent_index != ci) { emit_error(s, ci, ERR_NO_PREVIOUS_OPPONENT, NULL); return; }
    struct Client *other = &s->clients[other_index];
    if (!strcmp(command, REQ_REMATCH)) {
        if (other->rematch_from != -1 || c->rematch_from != -1) { emit_error(s, ci, ERR_REMATCH_PENDING, NULL); return; }
        c->ready = 0; other->rematch_from = ci;
        emit(s, other_index, MSG_REMATCH_REQUEST " %s", c->account.username);
        emit(s, ci, MSG_REMATCH_SENT " %s", other->account.username);
    } else {
        if (c->rematch_from != other_index) { emit_error(s, ci, ERR_NO_REMATCH, NULL); return; }
        c->rematch_from = -1;
        if (!strcmp(command, REQ_ACCEPT_REMATCH)) {
            if (!start_match(s, other_index, ci, REMATCH_MATCH)) c->rematch_from = other_index;
        } else {
            emit(s, other_index, MSG_REMATCH_DECLINED " %s", c->account.username);
            emit(s, ci, MSG_DECLINE_REMATCH_OK " %s", other->account.username);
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
    if (strlen(message) >= sizeof(copy)) { emit_error(s, ci, ERR_INVALID_MESSAGE, "Message too long"); return; }
    strcpy(copy, message);
    char *argv[32], *save = NULL;
    int argc = 0;
    for (char *word = strtok_r(copy, " \t", &save); word; word = strtok_r(NULL, " \t", &save)) {
        if (argc == 32) { emit_error(s, ci, ERR_BAD_ARGUMENTS, "Too many arguments"); return; }
        argv[argc++] = word;
    }
    if (!argc || strlen(argv[0]) > 31) { emit_error(s, ci, ERR_UNKNOWN_COMMAND, NULL); return; }
    const char *command = argv[0];
    if (!strcmp(command, REQ_HELLO) && argc == 1) { emit(s, ci, MSG_WELCOME); return; }
    if (!strcmp(command, REQ_PING) && argc == 1) { emit(s, ci, MSG_PONG); return; }
    if (!strcmp(command, REQ_QUIT) && argc == 1) {
        logout_client(s, ci, "DISCONNECT"); emit(s, ci, MSG_BYE); c->closing = 1; return;
    }
    if (!strcmp(command, REQ_REGISTER) || !strcmp(command, REQ_LOGIN)) {
        if (c->logged_in) { emit_error(s, ci, ERR_ALREADY_LOGGED_IN, NULL); return; }
        if (argc != 3 || !valid_username(argv[1]) || !valid_password(argv[2])) { emit_error(s, ci, ERR_CREDENTIAL_FORMAT, NULL); return; }
        if (!strcmp(command, REQ_REGISTER)) {
            int result = register_account(s->db, argv[1], argv[2]);
            if (result == 1) emit(s, ci, MSG_REGISTER_OK);
            else emit_error(s, ci, result == 0 ? ERR_USERNAME_TAKEN : ERR_STORAGE, NULL);
        } else {
            if (find_online_client(s, argv[1]) != -1) { emit_error(s, ci, ERR_ACCOUNT_ONLINE, NULL); return; }
            struct Account account;
            int result = authenticate_account(s->db, argv[1], argv[2], &account);
            if (result == 1) {
                c->account = account; c->logged_in = 1;
                emit(s, ci, MSG_LOGIN_OK " %s", account.username);
            } else emit_error(s, ci, result == 0 ? ERR_BAD_CREDENTIALS : ERR_STORAGE, NULL);
        }
        return;
    }
    if (!c->logged_in) { emit_error(s, ci, ERR_LOGIN_REQUIRED, NULL); return; }
    if (!strcmp(command, REQ_STATS) || !strcmp(command, REQ_HISTORY) || !strcmp(command, REQ_REPLAY) || !strcmp(command, REQ_LEADERBOARD)) {
        send_query(s, ci, command, argc, argv); return;
    }
    if (!strcmp(command, REQ_CHALLENGE) || !strcmp(command, REQ_ACCEPT_CHALLENGE) || !strcmp(command, REQ_DECLINE_CHALLENGE)) {
        if (argc != 2) {
            char usage[64];
            snprintf(usage, sizeof(usage), "Use: %s <username>", command);
            emit_error(s, ci, ERR_BAD_ARGUMENTS, usage);
        } else challenge(s, ci, command, argv[1]);
        return;
    }
    if (!strcmp(command, REQ_PLACE_FLEET) || !strcmp(command, REQ_SHOOT) ||
        !strcmp(command, REQ_SHOW_BOARD) || !strcmp(command, REQ_SHOW_OPPONENT) ||
        !strcmp(command, REQ_RESIGN) || !strcmp(command, REQ_PAUSE) || !strcmp(command, REQ_RESUME) ||
        !strcmp(command, REQ_DRAW) || !strcmp(command, REQ_ACCEPT_DRAW) || !strcmp(command, REQ_DECLINE_DRAW)) {
        handle_game_command(s, ci, command, argc, argv); return;
    }
    if (argc != 1) { emit_error(s, ci, ERR_BAD_ARGUMENTS, NULL); return; }
    if (!strcmp(command, REQ_LOGOUT)) {
        logout_client(s, ci, "LOGOUT"); emit(s, ci, MSG_LOGOUT_OK);
    } else if (!strcmp(command, REQ_READY) || !strcmp(command, REQ_UNREADY)) {
        if (!available(s, ci)) { emit_error(s, ci, ERR_ALREADY_IN_MATCH, NULL); return; }
        if (!strcmp(command, REQ_READY)) {
            if (!c->ready) { c->queued_at = server_now(s); c->queue_order = ++s->queue_order; c->ready = 1; }
            emit(s, ci, MSG_READY_OK);
        } else { c->ready = 0; emit(s, ci, MSG_UNREADY_OK); }
    } else if (!strcmp(command, REQ_LIST_READY) || !strcmp(command, REQ_LIST_ONLINE) || !strcmp(command, REQ_LIST_CHALLENGES)) {
        lists(s, ci, command);
    } else if (!strcmp(command, REQ_REMATCH) || !strcmp(command, REQ_ACCEPT_REMATCH) || !strcmp(command, REQ_DECLINE_REMATCH)) {
        rematch(s, ci, command);
    } else emit_error(s, ci, ERR_UNKNOWN_COMMAND, NULL);
}
