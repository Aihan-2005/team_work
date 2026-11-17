    started = time.perf_counter()
    solved = backtrack(0)
    elapsed = time.perf_counter() - started
    if solved:
        output = [list(row) for row in grid]
        for slot in slots:
            word = assignment[slot.number]
            for (r, c), letter in zip(slot.cells, word):
                output[r][c] = letter
        rendered = "\n".join("".join(row) for row in output)
    else:
        rendered = "No solution"
    return {
        "solved": solved, "grid": rendered, "slots": slots,
        "domains": domains, "crossings": crossings,
        "assignment": assignment.copy(), "elapsed": elapsed, "tried": tried,
        "word_count": len(words)
    }

def main():
    parser = argparse.ArgumentParser(description="Solve a crossword from structure and vocabulary files.")
    parser.add_argument("structure")
    parser.add_argument("words")
    args = parser.parse_args()
    result = solve(args.structure, args.words)
    print(result["grid"])
    print(f"Elapsed search time: {result['elapsed']:.6f} seconds")
    print(f"Candidate assignments tried: {result['tried']}")
    print(f"Slots: {len(result['slots'])}")
    if not result["solved"]:
        print("Status: No solution")
    else:
        print("Status: Solved")

if __name__ == "__main__":
    main()

