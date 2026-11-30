import input_handler
import time

# this solution solves at O(|words|*|slots|) per backtrack call and we do many of those overall 
# is exponential: O(|words|^|slots|)
# with no backtracking, Best case scenario it would be: O(|slots|^2 * |words|)
# since we do exhautive search on collisions
# this can be reduced to O(|neighbors|) for collision checkings which is still exponential

"""
solve returns:
result: <hashmap>
{
    grid: str (with \n's at row end) 
    solved: bool
    elapsed: int
    tried: int
    slots: list[slot] (fitted slots)
    word_count: int 
}
"""
def quick_sort_wflag(L, R, arr, flag_arr):
    if(L>=R):
        return arr
    l = L
    r = R
    #naive choice of pivot

    pivot = len(flag_arr[l])
    while l<=r:
        while len(flag_arr[l]) < pivot:
            l+=1
        while len(flag_arr[r]) > pivot:
            r-=1
        if(l<=r):
            #for the sake of simplicity
            #1: Update swaped slots .id
            temp = arr[l].id
            arr[l].id = arr[r].id
            arr[r].id = temp

            #2: their inplacement
            temp = arr[l]
            arr[l] = arr[r]
            arr[r] = temp
            
            #3: their inplacement in D
            temp = flag_arr[l]
            flag_arr[l] = flag_arr[r]
            flag_arr[r] = temp
            l+=1
            r -= 1
    quick_sort_wflag(L,r, arr, flag_arr)
    quick_sort_wflag(l,R, arr, flag_arr)
def collides(slot_fir, slot_sec):
    # -1 if they do not collide
    # (i,j): i = index of the first word at the collision, j = index of the second word at the collision
    if(slot_fir.direction == "A" and slot_sec.direction == "D"):
        if(slot_fir.col + slot_fir.length > slot_sec.col and slot_sec.row + slot_sec.length > slot_fir.row and slot_sec.col >= slot_fir.col and slot_fir.row >= slot_sec.row):
            return (slot_sec.col-slot_fir.col, slot_fir.row-slot_sec.row)
        else:
            return -1
    elif(slot_fir.direction == "D" and slot_sec.direction == "A"):
        if(slot_sec.col + slot_sec.length > slot_fir.col and slot_fir.row + slot_fir.length > slot_sec.row and slot_sec.row >= slot_fir.row and slot_fir.col >= slot_sec.col):
            return (slot_sec.row - slot_fir.row, slot_fir.col-slot_sec.col)
        else:
            return -1
    else:
        return -1 

tried = 0

def backtrack(D, words, slots, cur_map, possessed, pointer) -> bool:
    # cur_map is a list of tuple indices that maps slot index i to word index j
    # cur_map[i] is -1 if slot i hasnt been mapped yet 
    # possessed is a list of booleans saying if word j is in possession
    # pointer is the first slot needed to be mapped
    # we update referenced tried as we go 
    global tried
    
    if pointer == len(slots):
        return True
    cur_slot = slots[pointer]
    for i in range(len(D[pointer])):
        #tried is updated for every word even infeasible ones
        tried += 1
        ok_word = True
        cand_word = words[D[pointer][i]]
        if possessed[cand_word] == True:
            continue
        else:
            #we need to check if this mapping of (slot, word) is sound with our current mapping
            #here we say, this can be done via a fast adjacency list of slots
            #slots i is adjacent to [slotj1, slotj2, ..., slotjn]
            #lets implement this first via naive search which is O(|slots|^2)
            for other_slots in slots:
                collision_area = collides(cur_slot, other_slots)
                if cur_map[other_slots.id] == -1 or collision_area == -1:
                    continue
                else:
                    idx_cur_slot = collision_area[0]
                    idx_other_slot = collision_area[1]
                    if(cand_word[idx_cur_slot] == words[cur_map[other_slots.id]][idx_other_slot]):
                        continue
                    else:
                        ok_word = False 
                        break
            if(ok_word == False):
                continue
            else:
                possessed[cand_word] = True
                cur_map[pointer] = D[pointer][i] #we match the cur_slot to that word which is D[pointer][i] which is basically the index of the cand_word in words
                pointer += 1
                #now with this configuration call on backtrack of pointer + 1 with the new configuration
                if(backtrack(D, words, slots, cur_map, possessed, pointer) == True):
                    return True
                else:
                    possessed[cand_word] = False
                    pointer -= 1
                    cur_map[pointer] = -1
                   
    return False
         
#solve is called on structure and words

def solve(structure_path: str, words_path: str):
    (grid, words, slots) = input_handler.load_problem(structure_path, words_path) 
    #fetch D[slots] which is a list of words feasible to inplace in slots[i] which is equal to domain of slots[i] under the mono constraint of |slot[i]| = |word[i]|
    #fabricating such would need T(n) = |slots|*|words|
    D = [[] for _ in range(len(slots))]
    for i in range(len(slots)):
        for j in range(len(words)):
            if slots[i].length == len(words[j]):
                D[i].append(j)
    #we pass this to backtracking instead of words as a whole
    
    #we also need slots be sorted via their D[i].length 

    quick_sort_wflag(0, len(slots)-1, slots, D)

    #slots: list[slot]
    """
    slot: 
        number: int ( the index of that slot )
        row: int
        col: int
        direction: str ( a for across and d for down )
        cells: tuple[cell] which is a tuple of positions of cells within that slot
    
    also a len property function to find its length, slot1.length
    """
    # lets fit every word to every slot
    # these two are the referenced values for the recursive edits
    cur_map = [-1] * len(slots)
    possessed = {}
    #initing possessed
    for word in words:
        possessed[word] = False
    pointer = 0
    
    result = {}
    result["solved"] = False
    result["elapsed"] = 0
    result["slots"] = slots
    result["word_count"] = len(words) 
    global tried

    start_t = time.perf_counter()
    if(backtrack(D, words, slots, cur_map, possessed, pointer) == True):
        #update time after function call
        elapsed_t = time.perf_counter()
        result["elapsed"] = elapsed_t - start_t
        #update solve status
        result["solved"] = True
        #update tried counter
        result["tried"] = tried
        #after backtrack call cur_map is now fetched ergo we can fill the grid
        #Note: grid: Sequence[str]
        grid = [list(row) for row in grid] #make grid mutable 
        for i in range(len(slots)):
            cur_slot = slots[i]
            pointed_word = words[cur_map[i]]
            counter = 0
            if cur_slot.direction == 'A':
                for c in range(cur_slot.col, cur_slot.col+cur_slot.length):
                    grid[cur_slot.row][c] = pointed_word[counter]
                    counter+=1
            else:
                for r in range(cur_slot.row, cur_slot.row+cur_slot.length):
                    grid[r][cur_slot.col] = pointed_word[counter]
                    counter+=1
        #Now the grid is filled
        result["grid"] = grid
    else:
        #the same for failure
        elapsed_t = time.perf_counter()
        result["elapsed"] = elapsed_t - start_t
        result["tried"] = tried

    return result
