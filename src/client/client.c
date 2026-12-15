#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#include "messages.h"
#include "protocol.h"

#define MESSAGE_SIZE 256

static int64_t monotonic_ms(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
    {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return (int64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

/*
 * Prints one server line according to its message name. The first word
 * names the message (see messages.h); the remaining words are its fields.
 * Unknown or list messages are shown as they arrived.
 */
static void show_message(const char *line)
{
    char name[32] = "";
    char a[64] = "", b[64] = "", c[64] = "", d[64] = "", e[64] = "";
    const char *rest = strchr(line, ' ');
    int fields;

    sscanf(line, "%31s", name);
    fields = sscanf(rest ? rest : "", "%63s %63s %63s %63s %63s", a, b, c, d, e);

    if (strcmp(name, MSG_ERROR) == 0 && fields >= 1)
    {
        const char *text = strchr(rest + 1, ' ');
        printf("Error %s: %s\n", a, text ? text + 1 : "");
    }
    else if (strcmp(name, MSG_BOARD_BEGIN) == 0)
    {
        printf("%s\n    1 2 3 4 5 6 7 8 9 10\n",
               strcmp(a, "OWN") == 0 ? "Your board:" : "Opponent board:");
    }
    else if (strcmp(name, MSG_BOARD_ROW) == 0 && fields == 2)
    {
        printf(" %s  ", a);
        for (size_t i = 0; b[i] != '\0'; i++)
        {
            printf("%c ", b[i]);
        }
        printf("\n");
    }
    else if (strcmp(name, MSG_BOARD_END) == 0)
    {
        printf("(. water  S your ship  X hit  O miss)\n");
    }
    else if (strcmp(name, MSG_YOUR_TURN) == 0)
    {
        printf("Your turn, %d s left. Use SHOOT <A1-J10>.\n", atoi(a) / 1000);
    }
    else if (strcmp(name, MSG_OPPONENT_TURN) == 0)
    {
        printf("Opponent's turn, %d s left.\n", atoi(a) / 1000);
    }
    else if (strcmp(name, MSG_SHOT_RESULT) == 0)
    {
        printf("Your shot at %s: %s\n", a, b);
    }
    else if (strcmp(name, MSG_OPPONENT_SHOT) == 0)
    {
        printf("Opponent shot at %s: %s\n", a, b);
    }
    else if (strcmp(name, MSG_SHIP_SUNK) == 0)
    {
        printf("You sank ship %s (length %s) placed at %s %s.\n", a, d, b, c);
    }
    else if (strcmp(name, MSG_YOUR_SHIP_SUNK) == 0)
    {
        printf("Your ship %s was sunk.\n", a);
    }
    else if (strcmp(name, MSG_TURN_TIMEOUT) == 0)
    {
        printf("%s ran out of time. Three turn timeouts in a match mean a loss.\n", a);
    }
    else if (strcmp(name, MSG_MATCH_FOUND) == 0)
    {
        printf("Match found: you play %s.\n", a);
    }
    else if (strcmp(name, MSG_MATCH_START) == 0)
    {
        printf("Match started.\n");
    }
    else if (strcmp(name, MSG_FLEET_BEGIN) == 0)
    {
        printf("Place %s ships within %d s, all in one PLACE_FLEET line:\n", a, atoi(b) / 1000);
    }
    else if (strcmp(name, MSG_FLEET_SHIP) == 0)
    {
        printf("  ship %s: %s, length %s\n", a, b, c);
    }
    else if (strcmp(name, MSG_FLEET_END) == 0)
    {
        printf("Example: PLACE_FLEET 1 A1 H 2 C1 H 3 E1 H 4 G1 H 5 I1 H\n");
    }
    else if (strcmp(name, MSG_AUTO_FLEET) == 0)
    {
        printf("Placement time is up: the server placed your fleet.\n");
    }
    else if (strcmp(name, MSG_OWN_SHIP) == 0)
    {
        printf("  ship %s at %s %s, length %s\n", a, b, c, d);
    }
    else if (strcmp(name, MSG_FLEET_READY) == 0)
    {
        printf("Fleet accepted. Waiting for the opponent.\n");
    }
    else if (strcmp(name, MSG_GAME_READY) == 0)
    {
        printf("Both fleets are ready: the battle begins.\n");
    }
    else if (strcmp(name, MSG_GAME_PAUSED) == 0)
    {
        printf("%s paused the game (%d s left on the turn).\n", a, atoi(b) / 1000);
    }
    else if (strcmp(name, MSG_GAME_RESUMED) == 0)
    {
        printf("%s resumed the game.\n", a);
    }
    else if (strcmp(name, MSG_DRAW_OFFER) == 0)
    {
        printf("%s offers a draw: ACCEPT_DRAW or DECLINE_DRAW.\n", a);
    }
    else if (strcmp(name, MSG_DRAW_OFFER_SENT) == 0)
    {
        printf("Draw offer sent.\n");
    }
    else if (strcmp(name, MSG_DRAW_DECLINED) == 0)
    {
        printf("%s declined the draw.\n", a);
    }
    else if (strcmp(name, MSG_GAME_RESULT) == 0 && fields == 5)
    {
        printf("Result: %s (%s), match #%s, rating %s (%+d).\n", a, b, c, d, atoi(e));
    }
    else if (strcmp(name, MSG_MATCH_ABORTED) == 0)
    {
        printf("Match #%s aborted (%s); ratings unchanged.\n", a, b);
    }
    else if (strcmp(name, MSG_CHALLENGE_FROM) == 0)
    {
        printf("%s challenges you: ACCEPT_CHALLENGE %s or DECLINE_CHALLENGE %s\n", a, a, a);
    }
    else if (strcmp(name, MSG_REMATCH_REQUEST) == 0)
    {
        printf("%s wants a rematch: ACCEPT_REMATCH or DECLINE_REMATCH\n", a);
    }
    else
    {
        printf("Server: %s\n", line);
    }
}

static int parse_port(const char *text, int *port)
{
    char *end;
    long value;

    errno = 0;
    value = strtol(text, &end, 10);

    if (errno != 0 || text[0] == '\0' || end[0] != '\0' || value < 1 || value > 65535)
    {
        return 0;
    }

    *port = (int)value;
    return 1;
}

int main(int argc, char *argv[])
{
    int port;

    if (argc != 3 || !parse_port(argv[2], &port))
    {
        fprintf(stderr, "Usage: %s <server IP> <port 1-65535>\n", argv[0]);
        return 1;
    }

    int server_fd = socket(AF_INET, SOCK_STREAM, 0);

    if (server_fd == -1)
    {
        perror("socket");
        return 1;
    }

    struct sockaddr_in server_address = {0};
    server_address.sin_family = AF_INET;
    server_address.sin_port = htons((unsigned short)port);

    if (inet_pton(AF_INET, argv[1], &server_address.sin_addr) != 1)
    {
        fprintf(stderr, "Invalid IPv4 address.\n");
        close(server_fd);
        return 1;
    }

    if (connect(server_fd, (struct sockaddr *)&server_address, sizeof(server_address)) == -1)
    {
        perror("connect");
        close(server_fd);
        return 1;
    }

    printf("Connected to the server.\n");

    char response[MESSAGE_SIZE];
    int receive_result = receive_line(server_fd, response, sizeof(response));

    if (receive_result != 1)
    {
        fprintf(stderr, "Connection closed during setup.\n");
        close(server_fd);
        return 1;
    }

    show_message(response);

    printf("Commands:\n");
    printf("  REGISTER <username> <password>\n");
    printf("  LOGIN <username> <password>\n");
    printf("  LOGOUT\n");
    printf("  READY, UNREADY, LIST_READY, LIST_ONLINE\n");
    printf("  CHALLENGE <username>\n");
    printf("  LIST_CHALLENGES\n");
    printf("  ACCEPT_CHALLENGE <username>, DECLINE_CHALLENGE <username>\n");
    printf("  WITHDRAW_CHALLENGE <username>\n");
    printf("  PLACE_FLEET <id cell H|V> repeated for all five ships\n");
    printf("    Example: PLACE_FLEET 1 A1 H 2 C1 H 3 E1 H 4 G1 H 5 I1 H\n");
    printf("  SHOW_BOARD\n");
    printf("  SHOOT <A1-J10>\n");
    printf("  SHOW_OPPONENT\n");
    printf("  PAUSE, RESUME, RESIGN\n");
    printf("  DRAW, ACCEPT_DRAW, DECLINE_DRAW\n");
    printf("  REMATCH, ACCEPT_REMATCH, DECLINE_REMATCH, WITHDRAW_REMATCH\n");
    printf("  STATS, HISTORY <offset>, LEADERBOARD <offset>\n");
    printf("  REPLAY <match_id> [after_sequence]\n");
    printf("READY queues for ranked play; challenges and rematches are unranked.\n");
    printf("Placement: 120 seconds (automatic fleet on expiry); turns: 30 seconds.\n");
    printf("  HELLO, PING, QUIT\n");

    char message[MESSAGE_SIZE];
    int input_open = 1;
    int quit_sent = 0;
    int show_prompt = 1;
    int64_t next_ping_ms = monotonic_ms();

    setvbuf(stdin, NULL, _IONBF, 0);

    while (1)
    {
        struct timeval heartbeat_wait;
        struct timeval *timeout = NULL;
        if (input_open && !quit_sent)
        {
            int64_t now = monotonic_ms();
            if (now >= next_ping_ms)
            {
                if (send_line(server_fd, REQ_PING " " HEARTBEAT_ARG) == -1)
                {
                    perror("send heartbeat");
                    break;
                }
                next_ping_ms = now + HEARTBEAT_INTERVAL_MS;
            }
            int64_t wait_ms = next_ping_ms - now;
            heartbeat_wait.tv_sec = wait_ms / 1000;
            heartbeat_wait.tv_usec = (wait_ms % 1000) * 1000;
            timeout = &heartbeat_wait;
        }

        if (show_prompt && input_open && !quit_sent)
        {
            printf("> ");
            fflush(stdout);
            show_prompt = 0;
        }

        fd_set read_fds;
        FD_ZERO(&read_fds);
        FD_SET(server_fd, &read_fds);

        if (input_open && !quit_sent)
        {
            FD_SET(STDIN_FILENO, &read_fds);
        }

        int ready = select(server_fd + 1, &read_fds, NULL, NULL, timeout);

        if (ready == -1)
        {
            if (errno == EINTR)
            {
                continue;
            }

            perror("select");
            break;
        }

        if (FD_ISSET(server_fd, &read_fds))
        {
            receive_result = receive_line(server_fd, response, sizeof(response));

            if (receive_result == 1)
            {
                printf("\n");
                show_message(response);

                if (strcmp(response, MSG_BYE) == 0)
                {
                    break;
                }

                show_prompt = 1;
            }
            else if (receive_result == 0)
            {
                printf("\nServer closed the connection.\n");
                break;
            }
            else
            {
                fprintf(stderr, "\nCould not receive a complete response.\n");
                break;
            }
        }

        if (!input_open || quit_sent || !FD_ISSET(STDIN_FILENO, &read_fds))
        {
            continue;
        }

        if (fgets(message, sizeof(message), stdin) == NULL)
        {
            input_open = 0;
            shutdown(server_fd, SHUT_WR);
            printf("\nInput ended. Waiting for server...\n");
            continue;
        }

        message[strcspn(message, "\r\n")] = '\0';

        if (message[0] == '\0')
        {
            show_prompt = 1;
            continue;
        }

        if (send_line(server_fd, message) == -1)
        {
            perror("send");
            break;
        }

        if (strcmp(message, "QUIT") == 0)
        {
            quit_sent = 1;
        }

        show_prompt = 1;
    }

    close(server_fd);
    return 0;
}
