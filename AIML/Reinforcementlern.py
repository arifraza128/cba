
import numpy as np
import random

# Environment: 5x5 grid
size = 5
goal = (4, 4)

# Actions: Up, Down, Left, Right
actions = {
    0: (-1, 0),
    1: (1, 0),
    2: (0, -1),
    3: (0, 1)
}

# Q-table
q_table = np.zeros((size, size, 4))

learning_rate = 0.1
discount = 0.9
epsilon = 0.2

# Training
for episode in range(1000):

    state = (0, 0)

    while state != goal:

        # Choose action
        if random.random() < epsilon:
            action = random.choice(list(actions.keys()))
        else:
            action = np.argmax(q_table[state[0], state[1]])

        # Move agent
        move = actions[action]

        new_state = (
            max(0, min(size - 1, state[0] + move[0])),
            max(0, min(size - 1, state[1] + move[1]))
        )

        # Reward
        reward = 100 if new_state == goal else -1

        # Update Q-value
        old_value = q_table[state[0], state[1], action]

        next_max = np.max(
            q_table[new_state[0], new_state[1]]
        )

        q_table[state[0], state[1], action] = (
            old_value + learning_rate *
            (reward + discount * next_max - old_value)
        )

        state = new_state

print("Training completed!")

# Test learned agent
state = (0, 0)
path = [state]

for _ in range(20):
    if state == goal:
        break

    action = np.argmax(q_table[state[0], state[1]])
    move = actions[action]

    state = (
        max(0, min(size - 1, state[0] + move[0])),
        max(0, min(size - 1, state[1] + move[1]))
    )

    path.append(state)

print("Learned path:", path)
