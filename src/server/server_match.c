#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "server.h"

static void release_match(struct Server *s, int index, int rematch)
{
    struct GameSession *g = &s->games[index];
    for (int p = 0; p < 2; ++p)
    {
        struct Client *c = &s->clients[g->client_indices[p]];
        c->game_index = c->game_player_index = -1;
        c->ready = 0;
        c->rematch_from = -1;
        c->last_opponent_index = rematch ? g->client_indices[1 - p] : -1;
    }
    memset(g, 0, sizeof(*g));
}

void abort_match(struct Server *s, int index)
{
    struct GameSession *g = &s->games[index];
    if (!g->active)
    {
        return;
    }
    const char *reason = s->shutting_down ? "SERVER_SHUTDOWN" : "SERVER_ERROR";
    storage_abort(s->db, g->id, reason);
    emit_both(s, g, MSG_MATCH_ABORTED " %lld %s", g->id, reason);
    release_match(s, index, 0);
}

int record_event(struct Server *s, int index, const char *format, ...)
{
    struct GameSession *g = &s->games[index];
    char payload[180];
    va_list args;
    va_start(args, format);
    int n = vsnprintf(payload, sizeof(payload), format, args);
    va_end(args);
    int ok = n >= 0 && n < (int)sizeof(payload) && storage_begin(s->db);
    if (ok)
    {
        ok = storage_event(s->db, g->id, server_now(s) - g->started_at, payload);
    }
    if (ok)
    {
        ok = storage_commit(s->db);
    }
    if (!ok)
    {
        storage_rollback(s->db);
        abort_match(s, index);
    }
    return ok;
}

int finish_match(struct Server *s, int index, int winner, const char *reason)
{
    struct GameSession *g = &s->games[index];
    if (!g->active)
    {
        return 0;
    }
    int ratings[2], deltas[2];
    if (!storage_finish(
            s->db, g->id, winner, reason, server_now(s) - g->started_at, ratings, deltas))
    {
        abort_match(s, index);
        return 0;
    }
    for (int p = 0; p < 2; ++p)
    {
        int client = g->client_indices[p];
        s->clients[client].account.rating = ratings[p];
        emit(s,
             client,
             MSG_GAME_RESULT " %s %s %lld %d %d",
             winner == -1  ? "DRAW"
             : winner == p ? "WIN"
                           : "LOSE",
             reason,
             g->id,
             ratings[p],
             deltas[p]);
    }
    release_match(s, index, 1);
    return 1;
}

int start_match(struct Server *s, int first, int second, enum MatchSource source)
{
    struct Client *a = &s->clients[first], *b = &s->clients[second];
    if (first == second || !a->logged_in || !b->logged_in || a->fd < 0 || b->fd < 0 || a->failed ||
        b->failed || a->closing || b->closing || a->game_index != -1 || b->game_index != -1)
    {
        return 0;
    }
    int index = -1;
    for (int i = 0; i < MAX_GAMES; ++i)
    {
        if (!s->games[i].active)
        {
            index = i;
            break;
        }
    }
    if (index == -1)
    {
        /* Both players learn why the match did not start, including the one who accepted. */
        emit_error(s, first, ERR_GAME_CAPACITY, NULL);
        emit_error(s, second, ERR_GAME_CAPACITY, NULL);
        return 0;
    }
    const char *name = source == MATCHMAKING_MATCH ? "MATCHMAKING"
                       : source == REMATCH_MATCH   ? "REMATCH"
                                                   : "CHALLENGE";
    int ratings[2] = {a->account.rating, b->account.rating};
    sqlite3_int64 id = storage_start(s->db, a->account.id, b->account.id, name, ratings);
    if (!id)
    {
        emit_error(s, first, ERR_STORAGE, NULL);
        emit_error(s, second, ERR_STORAGE, NULL);
        return 0;
    }
    cancel_challenges(s, first);
    cancel_challenges(s, second);
    cancel_rematches(s, first);
    cancel_rematches(s, second);
    struct GameSession *g = &s->games[index];
    memset(g, 0, sizeof(*g));
    g->active = 1;
    g->id = id;
    g->source = source;
    g->client_indices[0] = first;
    g->client_indices[1] = second;
    g->draw_offered_by = g->paused_by = -1;
    g->started_at = server_now(s);
    g->placement_deadline = g->started_at + PLACEMENT_MS;
    initialize_game(&g->game);
    for (int p = 0; p < 2; ++p)
    {
        int ci = g->client_indices[p];
        struct Client *c = &s->clients[ci];
        c->ready = 0;
        c->game_index = index;
        c->last_message_ms = g->started_at;
        c->game_player_index = p;
        if (source == MATCHMAKING_MATCH)
        {
            emit(s,
                 ci,
                 MSG_MATCH_FOUND " %s",
                 s->clients[g->client_indices[1 - p]].account.username);
        }
        emit(s, ci, MSG_MATCH_START);
        emit(s, ci, MSG_FLEET_BEGIN " %d %d", FLEET_SIZE, PLACEMENT_MS);
        for (int j = 0; j < FLEET_SIZE; ++j)
        {
            emit(s,
                 ci,
                 MSG_FLEET_SHIP " %d %s %d",
                 j + 1,
                 g->game.players[p].fleet[j].name,
                 g->game.players[p].fleet[j].length);
        }
        emit(s, ci, MSG_FLEET_END);
    }
    return 1;
}
