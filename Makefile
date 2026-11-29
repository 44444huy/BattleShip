CC = gcc
CFLAGS = -Wall -Wextra -std=c11 -D_POSIX_C_SOURCE=200809L
CPPFLAGS += -Isrc/game -Isrc/protocol -Isrc/server -Isrc/storage
LDLIBS_SERVER = -lsqlite3 -lcrypto -lm

GAME = src/game/game.c
STORAGE = src/storage/account.c src/storage/storage.c
CLIENT = src/client/client.c src/client/protocol.c
SERVER_CORE = src/server/server_state.c src/server/server_connection.c \
              src/server/server_commands.c src/server/server_lobby.c \
              src/server/server_match.c src/server/server_game.c \
              src/server/server_queries.c src/server/fleet.c $(STORAGE) $(GAME)
SERVER_HEADERS = src/server/server.h src/protocol/messages.h src/game/game.h \
                 src/storage/account.h src/storage/storage.h

all: battleship server client

battleship: src/local/main.c $(GAME) src/game/game.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(filter %.c,$^) -o $@

server: src/server/server.c $(SERVER_CORE) $(SERVER_HEADERS)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(filter %.c,$^) -o $@ $(LDLIBS_SERVER)

client: $(CLIENT) src/client/protocol.h src/protocol/messages.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(filter %.c,$^) -o $@

test: test_game test_account test_server
	./test_game
	./test_account
	./test_server

test_game: tests/test_game.c $(GAME) src/game/game.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(filter %.c,$^) -o $@

test_account: tests/test_account.c $(STORAGE) src/storage/account.h src/storage/storage.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(filter %.c,$^) -o $@ $(LDLIBS_SERVER)

test_server: tests/test_server.c $(SERVER_CORE) $(SERVER_HEADERS)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(filter %.c,$^) -o $@ $(LDLIBS_SERVER)

integration: server
	python3 tests/test_protocol.py ./server

format:
	clang-format -i src/*/*.c src/*/*.h tests/*.c

clean:
	rm -f battleship server client test_game test_account test_server

.PHONY: all test integration format clean
