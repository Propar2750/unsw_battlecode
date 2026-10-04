# Incremental build of the C++ tests (sanitizers on). Run from the repo root via tests/build.sh.
# One object per source under lab/cppport/obj; -MMD dependency files make a header edit rebuild only
# the objects that include it. The bot is bots/ourbot/*.cpp minus main.cpp (the tests have their own
# main); the tests are bots/ourbot/tests/*.cp (.cp, not .cpp/.cc, so neither unswbc's include nor
# --sandbox builds them into the bot). g++ reads .cp as C++ by its extension, so no -x is needed.
# zlib (-lz) reads the golden-case blobs (cases.cp).

BOT   := bots/ourbot
TESTS := $(BOT)/tests
OBJ   := lab/cppport/obj
BIN   := lab/cppport/bin/tests

CXX      ?= g++
CXXFLAGS := -std=c++20 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined \
            -fno-sanitize-recover=undefined -I$(BOT) -I$(TESTS) -MMD -MP
LDFLAGS  := -fsanitize=address,undefined
LDLIBS   := -lz

BOT_SRCS  := $(filter-out $(BOT)/main.cpp,$(wildcard $(BOT)/*.cpp))
TEST_SRCS := $(wildcard $(TESTS)/*.cp)
OBJS := $(patsubst $(BOT)/%.cpp,$(OBJ)/bot/%.o,$(BOT_SRCS)) \
        $(patsubst $(TESTS)/%.cp,$(OBJ)/tests/%.o,$(TEST_SRCS))

# Flag changes must rebuild everything: objects depend on a stamp holding the flags.
FLAGS_STAMP := $(OBJ)/flags.txt
FLAGS_NOW   := $(CXX) $(CXXFLAGS) $(LDFLAGS)
ifneq ($(file < $(FLAGS_STAMP)),$(FLAGS_NOW))
$(shell mkdir -p $(OBJ) && printf '%s' '$(FLAGS_NOW)' > $(FLAGS_STAMP))
endif

$(BIN): $(OBJS)
	@mkdir -p $(dir $@)
	$(CXX) $(LDFLAGS) $^ -o $@ $(LDLIBS)

$(OBJ)/bot/%.o: $(BOT)/%.cpp $(FLAGS_STAMP)
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(OBJ)/tests/%.o: $(TESTS)/%.cp $(FLAGS_STAMP)
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -c $< -o $@

-include $(OBJS:.o=.d)
