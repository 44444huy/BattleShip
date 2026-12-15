#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "server.h"

static void announce_turn(struct Server *s, struct GameSession *g)
{
    int64_t remaining = g->turn_deadline - server_now(s);
    if (remaining < 0)
    {
        remaining = 0;
    }
    for (int p = 0; p < 2; ++p)
    {
        emit(s,
             g->client_indices[p],
             "%s %lld",
             p == g->game.current_turn ? MSG_YOUR_TURN : MSG_OPPONENT_TURN,
             (long long)remaining);
    }
}

static void begin_play(struct Server *s, int index)
{
    struct GameSession *g = &s->games[index];
    if (!g->active || g->playing || !game_is_ready(&g->game))
    {
        return;
    }
    if (!record_event(s, index, "GAME_READY 0"))
    {
        return;
    }
    g->playing = 1;
    int64_t now = server_now(s);
    g->remaining_ms = TURN_MS;
    g->turn_deadline = now + TURN_MS;
    g->match_deadline = now + MATCH_MS;
    emit_both(s, g, MSG_GAME_READY);
    announce_turn(s, g);
}

void send_board(struct Server *s, int ci, int opponent)
{
    struct Client *c = &s->clients[ci];
    struct GameSession *g = &s->games[c->game_index];
    char view[BOARD_SIZE][BOARD_SIZE];
    const struct Player *player =
        &g->game.players[opponent ? 1 - c->game_player_index : c->game_player_index];
    if (opponent)
    {
        create_opponent_view(player->board, view);
    }
    else
    {
        memcpy(view, player->board, sizeof(view));
    }
    emit(s, ci, MSG_BOARD_BEGIN " %s", opponent ? "OPPONENT" : "OWN");
    for (int r = 0; r < BOARD_SIZE; ++r)
    {
        emit(s, ci, MSG_BOARD_ROW " %c %.*s", 'A' + r, BOARD_SIZE, view[r]);
    }
    emit(s, ci, MSG_BOARD_END);
}

static int
accept_fleet(struct Server *s, int index, int player, const struct Player *fleet, int automatic)
{
    struct GameSession *g = &s->games[index];
    int ok = storage_begin(s->db);
    for (int j = 0; ok && j < FLEET_SIZE; ++j)
    {
        const struct Ship *ship = &fleet->fleet[j];
        char event[160];
        snprintf(event,
                 sizeof(event),
                 "SHIP %d %d %c%d %c %d %s",
                 player,
                 j + 1,
                 'A' + ship->row,
                 ship->column + 1,
                 ship->direction == HORIZONTAL ? 'H' : 'V',
                 ship->length,
                 automatic ? "AUTO" : "MANUAL");
        ok = storage_event(s->db, g->id, server_now(s) - g->started_at, event);
    }
    if (ok)
    {
        ok = storage_commit(s->db);
    }
    if (!ok)
    {
        storage_rollback(s->db);
        abort_match(s, index);
        return 0;
    }
    g->game.players[player] = *fleet;
    int ci = g->client_indices[player];
    if (automatic)
    {
        emit(s, ci, MSG_AUTO_FLEET);
        /* Geometry lets a GUI draw separate adjacent ships correctly. */
        for (int j = 0; j < FLEET_SIZE; ++j)
        {
            const struct Ship *ship = &fleet->fleet[j];
            emit(s,
                 ci,
                 MSG_OWN_SHIP " %d %c%d %c %d",
                 j + 1,
                 'A' + ship->row,
                 ship->column + 1,
                 ship->direction == HORIZONTAL ? 'H' : 'V',
                 ship->length);
        }
        send_board(s, ci, 0);
    }
    emit(s, ci, MSG_FLEET_READY);
    begin_play(s, index);
    return 1;
}

static int coordinate(const char *text, int *row, int *column)
{
    size_t n = strlen(text);
    if (n < 2 || n > 3 || text[1] < '1' || text[1] > '9' ||
        (n == 3 && !(text[1] == '1' && text[2] == '0')))
    {
        return 0;
    }
    return parse_coordinate(text, row, column);
}

static void place_fleet(struct Server *s, int ci, int argc, char **argv)
{
    struct Client *c = &s->clients[ci];
    struct GameSession *g = &s->games[c->game_index];
    if (g->playing || all_ships_placed(g->game.players[c->game_player_index].fleet))
    {
        emit_error(s, ci, ERR_FLEET_ACCEPTED, NULL);
        return;
    }
    if (argc != 1 + FLEET_SIZE * 3)
    {
        emit_error(
            s, ci, ERR_BAD_ARGUMENTS, "Use: PLACE_FLEET <id coordinate H|V> repeated five times");
        return;
    }
    struct Player candidate;
    initialize_player(&candidate);
    for (int j = 1; j < argc; j += 3)
    {
        int row, column, direction;
        if (strlen(argv[j]) != 1 || argv[j][0] < '1' || argv[j][0] > '5' ||
            !coordinate(argv[j + 1], &row, &column) || strlen(argv[j + 2]) != 1 ||
            !parse_direction(argv[j + 2], &direction) ||
            !place_ship(
                candidate.board, &candidate.fleet[argv[j][0] - '1'], row, column, direction))
        {
            emit_error(s, ci, ERR_INVALID_FLEET, NULL);
            return;
        }
    }
    if (!all_ships_placed(candidate.fleet))
    {
        emit_error(s, ci, ERR_INCOMPLETE_FLEET, NULL);
        return;
    }
    accept_fleet(s, c->game_index, c->game_player_index, &candidate, 0);
}

static int sunk_ship(const struct Player *defender, int row, int column)
{
    for (int j = 0; j < FLEET_SIZE; ++j)
    {
        const struct Ship *ship = &defender->fleet[j];
        for (int k = 0; k < ship->length; ++k)
        {
            if (row == ship->row + (ship->direction == VERTICAL ? k : 0) &&
                column == ship->column + (ship->direction == HORIZONTAL ? k : 0))
            {
                return is_ship_sunk(defender->board, ship) ? j : -1;
            }
        }
    }
    return -1;
}

static void shoot_command(struct Server *s, int ci, int argc, char **argv)
{
    struct Client *c = &s->clients[ci];
    int index = c->game_index, actor = c->game_player_index;
    struct GameSession *g = &s->games[index];
    int row, column;
    if (argc != 2 || !coordinate(argv[1], &row, &column))
    {
        emit_error(s, ci, ERR_BAD_ARGUMENTS, "Use: SHOOT <A1-J10>");
        return;
    }
    if (!g->playing)
    {
        emit_error(s, ci, ERR_FLEETS_NOT_READY, NULL);
        return;
    }
    if (g->paused || g->draw_offered_by != -1)
    {
        emit_error(s, ci, ERR_GAME_SUSPENDED, NULL);
        return;
    }
    if (g->game.current_turn != actor)
    {
        emit_error(s, ci, ERR_NOT_YOUR_TURN, NULL);
        return;
    }
    struct Game candidate = g->game;
    int result = play_turn(&candidate, row, column);
    if (result != SHOT_HIT && result != SHOT_MISS)
    {
        emit_error(s, ci, ERR_ALREADY_SHOT, NULL);
        return;
    }
    int sunk = result == SHOT_HIT ? sunk_ship(&candidate.players[1 - actor], row, column) : -1;
    const char *result_text = result == SHOT_HIT ? "HIT" : "MISS";
    char event[160];
    snprintf(event, sizeof(event), "SHOT %d %c%d %s", actor, 'A' + row, column + 1, result_text);
    int ok = storage_begin(s->db);
    if (ok)
    {
        ok = storage_event(s->db, g->id, server_now(s) - g->started_at, event);
    }
    if (ok && sunk >= 0)
    {
        const struct Ship *ship = &candidate.players[1 - actor].fleet[sunk];
        snprintf(event,
                 sizeof(event),
                 "SUNK %d %d %c%d %c %d",
                 1 - actor,
                 sunk + 1,
                 'A' + ship->row,
                 ship->column + 1,
                 ship->direction == HORIZONTAL ? 'H' : 'V',
                 ship->length);
        ok = storage_event(s->db, g->id, server_now(s) - g->started_at, event);
    }
    if (ok)
    {
        ok = storage_commit(s->db);
    }
    if (!ok)
    {
        storage_rollback(s->db);
        abort_match(s, index);
        return;
    }
    g->game = candidate;
    emit(s, ci, MSG_SHOT_RESULT " %c%d %s", 'A' + row, column + 1, result_text);
    int defender = g->client_indices[1 - actor];
    emit(s, defender, MSG_OPPONENT_SHOT " %c%d %s", 'A' + row, column + 1, result_text);
    if (sunk >= 0)
    {
        const struct Ship *ship = &candidate.players[1 - actor].fleet[sunk];
        emit(s,
             ci,
             MSG_SHIP_SUNK " %d %c%d %c %d",
             sunk + 1,
             'A' + ship->row,
             ship->column + 1,
             ship->direction == HORIZONTAL ? 'H' : 'V',
             ship->length);
        emit(s, defender, MSG_YOUR_SHIP_SUNK " %d", sunk + 1);
    }
    if (g->game.game_over)
    {
        finish_match(s, index, actor, "ALL_SHIPS_SUNK");
        return;
    }
    g->turn_deadline = server_now(s) + TURN_MS;
    announce_turn(s, g);
}

static void freeze_timer(struct Server *s, struct GameSession *g)
{
    if (!g->paused && g->draw_offered_by == -1)
    {
        g->remaining_ms = g->turn_deadline - server_now(s);
    }
}

static void resume_timer(struct Server *s, struct GameSession *g)
{
    if (!g->paused && g->draw_offered_by == -1)
    {
        g->turn_deadline = server_now(s) + g->remaining_ms;
        announce_turn(s, g);
    }
}

static void resume_game(struct Server *s, int index, int player, int expired)
{
    struct GameSession *g = &s->games[index];
    if (!record_event(s, index, "RESUME %d", player))
    {
        return;
    }
    g->paused = 0;
    g->paused_by = -1;
    if (expired)
    {
        emit_both(s, g, MSG_GAME_PAUSE_EXPIRED);
    }
    else
    {
        emit_both(s, g, MSG_GAME_RESUMED " %s", s->clients[g->client_indices[player]].account.username);
    }
    resume_timer(s, g);
}

void handle_game_command(struct Server *s, int ci, const char *command, int argc, char **argv)
{
    struct Client *c = &s->clients[ci];
    if (c->game_index == -1)
    {
        emit_error(s, ci, ERR_NOT_IN_MATCH, NULL);
        return;
    }
    int index = c->game_index, p = c->game_player_index;
    struct GameSession *g = &s->games[index];
    if (!strcmp(command, REQ_PLACE_FLEET))
    {
        place_fleet(s, ci, argc, argv);
        return;
    }
    if (!strcmp(command, REQ_SHOOT))
    {
        shoot_command(s, ci, argc, argv);
        return;
    }
    if (argc != 1)
    {
        emit_error(s, ci, ERR_BAD_ARGUMENTS, NULL);
        return;
    }
    if (!strcmp(command, REQ_SHOW_BOARD) || !strcmp(command, REQ_SHOW_OPPONENT))
    {
        send_board(s, ci, !strcmp(command, REQ_SHOW_OPPONENT));
        return;
    }
    if (!strcmp(command, REQ_RESIGN))
    {
        finish_match(s, index, 1 - p, "RESIGN");
        return;
    }
    if (!g->playing)
    {
        emit_error(s, ci, ERR_FLEETS_NOT_READY, NULL);
        return;
    }
    if (!strcmp(command, REQ_PAUSE))
    {
        if (g->paused || g->draw_offered_by != -1)
        {
            emit_error(s, ci, ERR_ALREADY_SUSPENDED, NULL);
            return;
        }
        if (g->pause_used[p])
        {
            emit_error(s, ci, ERR_ALREADY_SUSPENDED, "Pause already used this match");
            return;
        }
        g->pause_deadline = server_now(s) + PAUSE_MS;
        /* Freeze at command handling time, not after the disk commit latency. */
        freeze_timer(s, g);
        if (!record_event(s, index, "PAUSE %d", p))
        {
            return;
        }
        g->paused = 1;
        g->paused_by = p;
        g->pause_used[p] = 1;
        emit_both(
            s, g, MSG_GAME_PAUSED " %s %lld", c->account.username, (long long)g->remaining_ms);
    }
    else if (!strcmp(command, REQ_RESUME))
    {
        if (!g->paused || g->paused_by != p)
        {
            emit_error(s, ci, ERR_NOT_PAUSER, NULL);
            return;
        }
        resume_game(s, index, p, 0);
    }
    else if (!strcmp(command, REQ_DRAW))
    {
        if (g->draw_offered_by != -1)
        {
            emit_error(s, ci, ERR_DRAW_PENDING, NULL);
            return;
        }
        if (g->draw_offers[p] >= MAX_DRAW_OFFERS)
        {
            emit_error(s, ci, ERR_DRAW_PENDING, "Draw offer limit reached");
            return;
        }
        g->draw_deadline = server_now(s) + DRAW_OFFER_MS;
        freeze_timer(s, g);
        if (!record_event(s, index, "DRAW_OFFER %d", p))
        {
            return;
        }
        g->draw_offered_by = p;
        ++g->draw_offers[p];
        emit(s, ci, MSG_DRAW_OFFER_SENT);
        emit(s, g->client_indices[1 - p], MSG_DRAW_OFFER " %s", c->account.username);
    }
    else
    {
        if (g->draw_offered_by == -1 || g->draw_offered_by == p)
        {
            emit_error(s, ci, ERR_NO_DRAW_OFFER, NULL);
            return;
        }
        if (!strcmp(command, REQ_ACCEPT_DRAW))
        {
            finish_match(s, index, -1, "DRAW_ACCEPTED");
            return;
        }
        if (!record_event(s, index, "DRAW_DECLINED %d", p))
        {
            return;
        }
        g->draw_offered_by = -1;
        emit_both(s, g, MSG_DRAW_DECLINED " %s", c->account.username);
        resume_timer(s, g);
    }
}

static int count_sunk_ships(const struct Player *player)
{
    int count = 0;
    for (int j = 0; j < FLEET_SIZE; ++j)
    {
        if (is_ship_sunk(player->board, &player->fleet[j]))
        {
            ++count;
        }
    }
    return count;
}

void process_deadlines(struct Server *s)
{
    int64_t now = server_now(s);
    for (int i = 0; i < MAX_CLIENTS; ++i)
    {
        struct Client *c = &s->clients[i];
        if (c->heartbeat_enabled && c->game_index >= 0 &&
            now - c->last_message_ms >= HEARTBEAT_TIMEOUT_MS)
        {
            /* The event loop handles this like a failed socket. */
            c->failed = 1;
        }
    }
    for (int i = 0; i < MAX_GAMES; ++i)
    {
        struct GameSession *g = &s->games[i];
        if (!g->active || s->clients[g->client_indices[0]].failed ||
            s->clients[g->client_indices[1]].failed)
        {
            continue;
        }
        if (g->playing && now >= g->match_deadline)
        {
            int score0 = count_sunk_ships(&g->game.players[1]);
            int score1 = count_sunk_ships(&g->game.players[0]);
            int winner = score0 == score1 ? -1 : (score0 > score1 ? 0 : 1);
            finish_match(s, i, winner, "MATCH_TIMEOUT");
            continue;
        }
        if (g->paused && now >= g->pause_deadline)
        {
            resume_game(s, i, g->paused_by, 1);
            if (!g->active)
            {
                continue;
            }
        }
        if (g->draw_offered_by != -1 && now >= g->draw_deadline)
        {
            if (!record_event(s, i, "DRAW_EXPIRED %d", g->draw_offered_by))
            {
                continue;
            }
            g->draw_offered_by = -1;
            emit_both(s, g, MSG_DRAW_EXPIRED);
            resume_timer(s, g);
        }
        if (!g->playing && now >= g->placement_deadline)
        {
            for (int p = 0; p < 2 && g->active; ++p)
            {
                if (all_ships_placed(g->game.players[p].fleet))
                {
                    continue;
                }
                struct Player fleet;
                if (!generate_random_fleet(&fleet, s->random, s->random_context))
                {
                    abort_match(s, i);
                    break;
                }
                accept_fleet(s, i, p, &fleet, 1);
            }
        }
        else if (g->playing && !g->paused && g->draw_offered_by == -1 && now >= g->turn_deadline)
        {
            int p = g->game.current_turn;
            if (!record_event(s, i, "TIMEOUT %d", p))
            {
                continue;
            }
            emit_both(
                s, g, MSG_TURN_TIMEOUT " %s", s->clients[g->client_indices[p]].account.username);
            if (++g->turn_timeouts[p] >= MAX_TURN_TIMEOUTS)
            {
                finish_match(s, i, 1 - p, "TURN_TIMEOUT_LIMIT");
                continue;
            }
            g->game.current_turn = 1 - p;
            g->turn_deadline = server_now(s) + TURN_MS;
            announce_turn(s, g);
        }
    }
}

int64_t next_wakeup_ms(struct Server *s)
{
    int64_t now = server_now(s), wait = -1;
    for (int i = 0; i < MAX_CLIENTS; ++i)
    {
        if (s->clients[i].ready)
        {
            wait = 1000;
            break;
        }
    }
    for (int i = 0; i < MAX_GAMES; ++i)
    {
        struct GameSession *g = &s->games[i];
        if (!g->active)
        {
            continue;
        }
        int64_t deadline = g->playing ? g->match_deadline : g->placement_deadline;
        if (g->playing)
        {
            if (g->paused && g->pause_deadline < deadline)
            {
                deadline = g->pause_deadline;
            }
            if (g->draw_offered_by != -1 && g->draw_deadline < deadline)
            {
                deadline = g->draw_deadline;
            }
            if (!g->paused && g->draw_offered_by == -1 && g->turn_deadline < deadline)
            {
                deadline = g->turn_deadline;
            }
        }
        int64_t left = deadline - now;
        if (left < 0)
        {
            left = 0;
        }
        if (wait < 0 || left < wait)
        {
            wait = left;
        }
    }
    return wait;
}
