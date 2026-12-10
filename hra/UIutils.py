import matplotlib.pyplot as plt
f = [(1,1), (1,2), (1,3), (1,4), (2,1), (2,2), (2,3), (2,4), (3,1), (3,2), (3,3), (3,4), (4,1), (4,2), (4,3), (4,4)]

global grid, diff, cacheddiff
grid = [[False for _ in range(5)] for _ in range(5)]
diff = [4, 3]
cacheddiff = [4, 3]

def up(x, y):
    if x == 5 or y == 5:
        return
    grid[len(grid)-y][x-1] = True
    if cacheddiff[1] > cacheddiff[0]:
        cacheddiff[0] += diff[0]
        up(x, y+1)
    else:
        cacheddiff[0] -= diff[1]
        right(x+1, y)

def right(x, y):
    grid[len(grid)-y][x-1] = True
    if x == 5 or y == 5:
        return
    if cacheddiff[0] > cacheddiff[1]:
        cacheddiff[0] -= diff[1]
        right(x+1, y)
    else:
        cacheddiff[0] += diff[1]
        up(x, y+1)

right(1, 1)

print("\n".join(" ".join(str(cell) for cell in row) for row in grid))