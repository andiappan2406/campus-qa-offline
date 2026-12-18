"""Builds profile.db: one compact, tagged card per student plus role, course and rule cards.
Run from this folder:   python build_profile_db.py
Optional:               python build_profile_db.py <student.db> <placement.db>
"""
import glob, os, sys
import profile_cards as pc

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def find(rel_list, given=None):
    if given:
        return given
    for rel in rel_list:
        for base in (HERE, ROOT):
            p = os.path.join(base, rel)
            if os.path.exists(p):
                return p
    sys.exit("Could not find " + rel_list[0])


def find_policy():
    for base in (HERE, ROOT):
        for pat in ("Academic Policies*/knowledge.db", "knowledge.db", "Retrieval/knowledge.db"):
            hits = glob.glob(os.path.join(base, pat))
            if hits:
                return hits[0]
    return None


if __name__ == "__main__":
    st = find(["Student Database/student.db", "student.db"], sys.argv[1] if len(sys.argv) > 1 else None)
    pl = find(["Placement Database/placement.db", "placement.db"], sys.argv[2] if len(sys.argv) > 2 else None)
    out = os.path.join(HERE, "profile.db")
    kn = sys.argv[3] if len(sys.argv) > 3 else find_policy()
    print("policy   :", kn, "\nstudent  :", st, "\nplacement:", pl, "\noutput   :", out)
    pc.build(st, pl, out, policy_path=kn)
    print("Done. Now run: python validate_profile_db.py")
