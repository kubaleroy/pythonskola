
class Structures:

    U = [
        [False, False, False, False],
        [False, True, True, True],
        [False, True, True, True],
        [False, False, False, False],
    ],2

    I = [
        [False, False, False],
        [True, False, True],
        [True, False, True],
        [False, False, False],
    ],3
    T = [
        [False, False, False],
        [True, False, True],
        [True, False, True],
        ], 3
    L = [
        [False, True, True],
        [False, True, True],
        [False, False, False],
        ], 2
    X = [
        [False, True, False],
        [True, False, True],
        [False, True, False],
    ], 3
    CX = [
        [True, False, True],
        [False, False, False],
        [True, False, True],
    ], 3

    #pozn use vectors instead, patterns are simplelines, define patterns in class
    def scale(pattern, size):
        pattern, expansion = pattern
        center = lambda x: x//2
        expand_dirs = {}
        ctiles = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)]
        startgrid = [[True for _ in range(size)] for _ in range(size)]
        for linid, line in enumerate(pattern):
            for rowid, item in enumerate(line):
                if item is False:
                    for i, close in enumerate(ctiles):
                        if all([0<=linid+close[0]<len(pattern) , 0<=rowid+close[1]<len(pattern[0])]) and pattern[linid+close[0]][rowid+close[1]] is False:
                            if i//4==0:
                                expand_dirs[(-close[0], -close[1])] = [linid,rowid]
                                continue
                            elif "0" not in str(expand_dirs.keys()):
                                expand_dirs[((-close[0], -close[1]))] =  [linid,rowid]

        diff = size - len(pattern)
        offset = center(diff)
        print(diff, expansion)
        if expansion%2>=diff%2:
            for dir in expand_dirs:
                start = expand_dirs[dir]
                startgrid[start[0]+offset][start[1]+offset] = False
                nextpos = lambda k: (start[0]+k*dir[0]+offset,start[1]+k*dir[1]+offset)
                k = 0
                while 0<=nextpos(k)[0]<len(startgrid) and 0<=nextpos(k)[1]<len(startgrid):
                    startgrid[nextpos(k)[0]][nextpos(k)[1]] = False
                    k+=1
        return startgrid
        



                            

print("\n".join([str(x) for x in Structures.scale(Structures.T, 5)]))