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

def backtrack(words, slots, cur_map, possessed, pointer) -> bool:
    # cur_map is a list of tuple indices that maps slot index i to word index j
    # cur_map[i] is -1 if slot i hasnt been mapped yet 
    # possessed is a list of booleans saying if word j is in possession
    # pointer is the first slot needed to be mapped
    # we update referenced tried as we go 
    global tried
    
    if pointer == len(slots):
        return True
    cur_slot = slots[pointer]
    for i in range(len(words)):
        #tried is updated for every word even infeasible ones
        tried += 1
        ok_word = True
        cand_word = words[i]
        if possessed[i] == True or len(cand_word) != cur_slot.length:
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
                possessed[i] = True
                cur_map[pointer] = i
                pointer += 1
                #now with this configuration call on backtrack of pointer + 1 with the new configuration
                if(backtrack(words, slots, cur_map, possessed, pointer) == True):
                    return True
                else:
                    possessed[i] = False
                    pointer -= 1
                    cur_map[pointer] = -1
                   
    return False
         
#solve is called on structure and words

def solve(structure_path: str, words_path: str):
    (grid, words, slots) = input_handler.load_problem(structure_path, words_path) 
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
    possessed = [False] * len(words)
    pointer = 0
    
    result = {}
    result["solved"] = False
    result["elapsed"] = 0
    result["slots"] = slots
    result["word_count"] = len(words) 
    global tried

    start_t = time.perf_counter()
    if(backtrack(words, slots, cur_map, possessed, pointer) == True):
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
