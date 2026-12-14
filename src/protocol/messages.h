#ifndef MESSAGES_H
#define MESSAGES_H

/*
 * The BattleShip application protocol in one place: every request name,
 * every server message name and every error code. The server and the
 * terminal client both include this file. PROTOCOL.md describes the fields.
 *
 * Wire format: one ASCII line per message, "NAME field field ...\n".
 * Errors are "ERROR <code> <text>"; the code groups follow the table below.
 */

/* Requests: client -> server */
#define REQ_HELLO "HELLO"
#define REQ_PING "PING"
#define HEARTBEAT_ARG "HEARTBEAT"
#define HEARTBEAT_INTERVAL_MS 15000
#define HEARTBEAT_TIMEOUT_MS 45000
#define REQ_QUIT "QUIT"
#define REQ_REGISTER "REGISTER"
#define REQ_LOGIN "LOGIN"
#define REQ_LOGOUT "LOGOUT"
#define REQ_READY "READY"
#define REQ_UNREADY "UNREADY"
#define REQ_LIST_ONLINE "LIST_ONLINE"
#define REQ_LIST_READY "LIST_READY"
#define REQ_LIST_CHALLENGES "LIST_CHALLENGES"
#define REQ_CHALLENGE "CHALLENGE"
#define REQ_ACCEPT_CHALLENGE "ACCEPT_CHALLENGE"
#define REQ_DECLINE_CHALLENGE "DECLINE_CHALLENGE"
#define REQ_REMATCH "REMATCH"
#define REQ_ACCEPT_REMATCH "ACCEPT_REMATCH"
#define REQ_DECLINE_REMATCH "DECLINE_REMATCH"
#define REQ_PLACE_FLEET "PLACE_FLEET"
#define REQ_SHOOT "SHOOT"
#define REQ_SHOW_BOARD "SHOW_BOARD"
#define REQ_SHOW_OPPONENT "SHOW_OPPONENT"
#define REQ_PAUSE "PAUSE"
#define REQ_RESUME "RESUME"
#define REQ_DRAW "DRAW"
#define REQ_ACCEPT_DRAW "ACCEPT_DRAW"
#define REQ_DECLINE_DRAW "DECLINE_DRAW"
#define REQ_RESIGN "RESIGN"
#define REQ_STATS "STATS"
#define REQ_LEADERBOARD "LEADERBOARD"
#define REQ_HISTORY "HISTORY"
#define REQ_REPLAY "REPLAY"

/* Replies and events: server -> client */
#define REQ_WITHDRAW_CHALLENGE "WITHDRAW_CHALLENGE"
#define MSG_WITHDRAW_CHALLENGE_OK "WITHDRAW_CHALLENGE_OK"
#define REQ_WITHDRAW_REMATCH "WITHDRAW_REMATCH"
#define MSG_WITHDRAW_REMATCH_OK "WITHDRAW_REMATCH_OK"
#define MSG_GAME_PAUSE_EXPIRED "GAME_PAUSE_EXPIRED"
#define MSG_DRAW_EXPIRED "DRAW_EXPIRED"
#define MSG_ERROR "ERROR"
#define MSG_CONNECTED "CONNECTED"
#define MSG_WELCOME "WELCOME"
#define MSG_PONG "PONG"
#define MSG_BYE "BYE"
#define MSG_REGISTER_OK "REGISTER_OK"
#define MSG_LOGIN_OK "LOGIN_OK"
#define MSG_LOGOUT_OK "LOGOUT_OK"
#define MSG_READY_OK "READY_OK"
#define MSG_UNREADY_OK "UNREADY_OK"
#define MSG_ONLINE_LIST "ONLINE_LIST"
#define MSG_ONLINE_PLAYER "ONLINE_PLAYER"
#define MSG_ONLINE_LIST_END "ONLINE_LIST_END"
#define MSG_READY_LIST "READY_LIST"
#define MSG_READY_PLAYER "READY_PLAYER"
#define MSG_READY_LIST_END "READY_LIST_END"
#define MSG_CHALLENGE_LIST "CHALLENGE_LIST"
#define MSG_CHALLENGER "CHALLENGER"
#define MSG_CHALLENGE_LIST_END "CHALLENGE_LIST_END"
#define MSG_CHALLENGE_SENT "CHALLENGE_SENT"
#define MSG_CHALLENGE_FROM "CHALLENGE_FROM"
#define MSG_CHALLENGE_DECLINED "CHALLENGE_DECLINED"
#define MSG_DECLINE_CHALLENGE_OK "DECLINE_CHALLENGE_OK"
#define MSG_CHALLENGE_CANCELLED "CHALLENGE_CANCELLED"
#define MSG_REMATCH_SENT "REMATCH_SENT"
#define MSG_REMATCH_REQUEST "REMATCH_REQUEST"
#define MSG_REMATCH_DECLINED "REMATCH_DECLINED"
#define MSG_DECLINE_REMATCH_OK "DECLINE_REMATCH_OK"
#define MSG_REMATCH_CANCELLED "REMATCH_CANCELLED"
#define MSG_MATCH_FOUND "MATCH_FOUND"
#define MSG_MATCH_START "MATCH_START"
#define MSG_FLEET_BEGIN "FLEET_BEGIN"
#define MSG_FLEET_SHIP "FLEET_SHIP"
#define MSG_FLEET_END "FLEET_END"
#define MSG_FLEET_READY "FLEET_READY"
#define MSG_AUTO_FLEET "AUTO_FLEET"
#define MSG_OWN_SHIP "OWN_SHIP"
#define MSG_GAME_READY "GAME_READY"
#define MSG_YOUR_TURN "YOUR_TURN"
#define MSG_OPPONENT_TURN "OPPONENT_TURN"
#define MSG_TURN_TIMEOUT "TURN_TIMEOUT"
#define MSG_BOARD_BEGIN "BOARD_BEGIN"
#define MSG_BOARD_ROW "BOARD_ROW"
#define MSG_BOARD_END "BOARD_END"
#define MSG_SHOT_RESULT "SHOT_RESULT"
#define MSG_OPPONENT_SHOT "OPPONENT_SHOT"
#define MSG_SHIP_SUNK "SHIP_SUNK"
#define MSG_YOUR_SHIP_SUNK "YOUR_SHIP_SUNK"
#define MSG_GAME_PAUSED "GAME_PAUSED"
#define MSG_GAME_RESUMED "GAME_RESUMED"
#define MSG_DRAW_OFFER_SENT "DRAW_OFFER_SENT"
#define MSG_DRAW_OFFER "DRAW_OFFER"
#define MSG_DRAW_DECLINED "DRAW_DECLINED"
#define MSG_GAME_RESULT "GAME_RESULT"
#define MSG_MATCH_ABORTED "MATCH_ABORTED"
#define MSG_STATS "STATS"
#define MSG_LEADERBOARD_BEGIN "LEADERBOARD_BEGIN"
#define MSG_RANK "RANK"
#define MSG_LEADERBOARD_END "LEADERBOARD_END"
#define MSG_HISTORY_BEGIN "HISTORY_BEGIN"
#define MSG_HISTORY_ITEM "HISTORY_ITEM"
#define MSG_HISTORY_END "HISTORY_END"
#define MSG_REPLAY_BEGIN "REPLAY_BEGIN"
#define MSG_REPLAY_EVENT "REPLAY_EVENT"
#define MSG_REPLAY_END "REPLAY_END"

/* Error codes: 1xx malformed line, 2xx account, 3xx lobby, 4xx match,
 * 5xx records, 6xx server resources. */
enum ErrorCode
{
    ERR_UNKNOWN_COMMAND = 100,
    ERR_BAD_ARGUMENTS = 101,
    ERR_INVALID_MESSAGE = 102,
    ERR_LOGIN_REQUIRED = 200,
    ERR_ALREADY_LOGGED_IN = 201,
    ERR_CREDENTIAL_FORMAT = 202,
    ERR_BAD_CREDENTIALS = 203,
    ERR_USERNAME_TAKEN = 204,
    ERR_ACCOUNT_ONLINE = 205,
    ERR_ALREADY_IN_MATCH = 300,
    ERR_PLAYER_UNAVAILABLE = 301,
    ERR_CHALLENGE_PENDING = 302,
    ERR_NO_CHALLENGE = 303,
    ERR_NO_PREVIOUS_OPPONENT = 304,
    ERR_REMATCH_PENDING = 305,
    ERR_NO_REMATCH = 306,
    ERR_NOT_IN_MATCH = 400,
    ERR_FLEETS_NOT_READY = 401,
    ERR_FLEET_ACCEPTED = 402,
    ERR_INVALID_FLEET = 403,
    ERR_INCOMPLETE_FLEET = 404,
    ERR_NOT_YOUR_TURN = 405,
    ERR_ALREADY_SHOT = 406,
    ERR_GAME_SUSPENDED = 407,
    ERR_ALREADY_SUSPENDED = 408,
    ERR_NOT_PAUSER = 409,
    ERR_DRAW_PENDING = 410,
    ERR_NO_DRAW_OFFER = 411,
    ERR_REPLAY_UNAVAILABLE = 500,
    ERR_SERVER_FULL = 600,
    ERR_GAME_CAPACITY = 601,
    ERR_STORAGE = 602
};

/* Default text sent after the code; a caller may send a more specific one. */
static inline const char *error_text(enum ErrorCode code)
{
    switch (code)
    {
    case ERR_UNKNOWN_COMMAND:
        return "Unknown command";
    case ERR_BAD_ARGUMENTS:
        return "Unexpected arguments";
    case ERR_INVALID_MESSAGE:
        return "Invalid or oversized message";
    case ERR_LOGIN_REQUIRED:
        return "Login required";
    case ERR_ALREADY_LOGGED_IN:
        return "Already logged in";
    case ERR_CREDENTIAL_FORMAT:
        return "Invalid username or password format";
    case ERR_BAD_CREDENTIALS:
        return "Invalid username or password";
    case ERR_USERNAME_TAKEN:
        return "Username already exists";
    case ERR_ACCOUNT_ONLINE:
        return "Account already online";
    case ERR_ALREADY_IN_MATCH:
        return "Already in a match";
    case ERR_PLAYER_UNAVAILABLE:
        return "Player is not available";
    case ERR_CHALLENGE_PENDING:
        return "Challenge already pending";
    case ERR_NO_CHALLENGE:
        return "No matching challenge";
    case ERR_NO_PREVIOUS_OPPONENT:
        return "No previous opponent available";
    case ERR_REMATCH_PENDING:
        return "Rematch request already pending";
    case ERR_NO_REMATCH:
        return "No rematch request";
    case ERR_NOT_IN_MATCH:
        return "Not in a match";
    case ERR_FLEETS_NOT_READY:
        return "Both fleets are not ready";
    case ERR_FLEET_ACCEPTED:
        return "Fleet already accepted";
    case ERR_INVALID_FLEET:
        return "Invalid fleet";
    case ERR_INCOMPLETE_FLEET:
        return "Incomplete fleet";
    case ERR_NOT_YOUR_TURN:
        return "Not your turn";
    case ERR_ALREADY_SHOT:
        return "Coordinate already shot";
    case ERR_GAME_SUSPENDED:
        return "Game is suspended";
    case ERR_ALREADY_SUSPENDED:
        return "Game is already suspended";
    case ERR_NOT_PAUSER:
        return "Only the player who paused can resume";
    case ERR_DRAW_PENDING:
        return "Draw offer already pending";
    case ERR_NO_DRAW_OFFER:
        return "No draw offer from opponent";
    case ERR_REPLAY_UNAVAILABLE:
        return "Replay unavailable";
    case ERR_SERVER_FULL:
        return "Server full";
    case ERR_GAME_CAPACITY:
        return "Server game capacity reached";
    case ERR_STORAGE:
        return "Storage unavailable";
    }
    return "Unknown error";
}

#endif
