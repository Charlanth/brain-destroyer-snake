#snake game in brainF

# Memory layout (a defined by host)
# 0  = status (1=play; 0=game over)
# 1  = direction (0=none; 1=up; 2=right; 3=down; 4=left)
# 2  = score
# 3  = food_x
# 4  = food_y
# 5  = width (host initializes)
# 6  = height (host initializes)
# 7  = snake_len
# 8  = sanake x coordinate
# 9  = sanake y coordinate

# Direction Temp cells
# 10 = temp cell
# 11 = temp cell
# 12 = temp cell

# Snake Head Temp Cells
# 13 = temp cell
# 14 = temp cell
# 15 = temp cell

# Board starts at cell 100: y*16 (plus) x

# Set game to playing
+ # cell 0: status = 1

>>>>>>>+++ # cell 7: snake_length = 3

# Head position
>++++++++ # cell 8: x = 8
>++++++++ # cell 9: y = 8

<<<<<<<<< # Go to cell 0

# Main game loop
[ # While cell 0 is 1 (playing)
    > # Go to cell 1; where direction is stored
    , # Read input (direction)

    [ # If input != 0 (direction is valid)
        [>>>>>>>>>+>+<<<<<<<<<<-] # Copy cell 1 to cell 10 and cell 11
        >>>>>>>>> # Move to cell 10
        [-[-[-[- # direction is 4 (left)
            <<- # Decrement cell 8
            >>> # Move to cell 11
            [-] # erase cell 11
            < # Move to cell 10
        ]]]]
        > # Move to cell 11

        [-<+>>+<] # Copy cell 11 to cell 10 and cell 12
        >[-<+>] # copy 12 to 11
        << # Move to cell 10
        [-[-[- # direction is 3 (down)
            <+ # Increment cell 9
            >> # Move to cell 11
            [-] # erase cell 11
            < # Move to cell 10
        ]]]
        > # Move to cell 11

        [-<+>>+<] # Copy cell 11 to cell 10 and cell 12
        >[-<+>] # copy 12 to 11
        << # Move to cell 10
        [-[- # direction is 2 (right)
            <<+ # Increment cell 8
            >>> # Move to cell 11
            [-] # erase cell 11
            < # Move to cell 10
        ]]
        > # Move to cell 11

        [-<+>>+<] # Copy cell 11 to cell 10 and cell 12
        >[-<+>] # copy 12 to 11
        << # Move to cell 10
        [- # direction is 1 (up)
            <- # Decrement cell 9
            >> # Move to cell 11
            [-] # erase cell 11
            < # Move to cell 10
        ]
        <<<<<<<<< # Move to cell 1
    ]
    < # Go back to cell 0

    # Handle new y coordinate
    >>>>>>>>>[->+>+<<] # Copy cell 9 to cell 10 and cell 11
    >>[-<<+>>] # Copy cell 11 to cell 9
    < # Move to cell 10
    [>>>++++++++++++++++<<<-] # Add 16 to cell 13 for every unit of cell 10

    # Handle new x coordinate
    <<[->>+>+<<<] # Copy cell 8 to cell 10 and cell 11
    >>>[-<<<+>>>] # Copy cell 11 to cell 8
    < # Move to cell 10
    [>>>+<<<-] # Add 1 to cell 13 for every unit of cell 10
    <<<<<<<<<< # Move to cell 0

    # Copy cell 13 to cell 97 and cell 98
    >>>>>>>>>>>>>[ 
        >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>> # Move 50 cells right
        >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>> # Move 34 cells right
        >+ # Increment cell 98
        <<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<< # Move 50 cells left
        <<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<< # Move 35 cells left
        -
    ]

    # Move to cell 99
    >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>> # Move 50 cells right
    >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>> # Move 35 cells right

    <[->>[>]+[<]<] # Glides to all cells until the cell that should have the head is reached
    >>[>]-<[-<] # draw a 255 value at the head and goes back picking up the trash

    # Return to cell 13
    <<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<< # Move 50 cells left
    <<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<< # Move 34 cells left

    # Idea: instead of x y store directly the position as a single cell

    <<<<<<<<<<<<< # Move back to cell 0
]