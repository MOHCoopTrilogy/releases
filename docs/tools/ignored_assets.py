"""Files that exist in a merged worktree but that git ignores (bug-14173): *.TGA, *.jpg, *.wav, *.skd ... are ignored in the mod, so a
branch that forgot `git add -f` merges, builds and runs in its own worktree and ships without them.

  python -I docs/tools/ignored_assets.py --into <int worktree> --paks <folder with the paks> [--paks ...] <merged worktree> [...]

Reports every ignored file of a merged worktree that is not in the int branch AND is
  MISSING  in no pak at all           -> exit 1
  OTHER    in a pak with other content -> exit 1
Files of a worktree that a pak holds with the same content are only counted. Reads only.
"""
import argparse, glob, hashlib, os, subprocess, sys, zipfile
EXT = {'.tga', '.jpg', '.jpeg', '.png', '.dds', '.wav', '.mp3', '.skd', '.skc', '.skb', '.ogg', '.tik', '.scr', '.shader', '.st', '.urc', '.cfg', '.txt', '.fxmap'}
SKIP = ('.git/', '__pycache__/', 'docs/', '_research/', 'save/', 'screenshots/')
TEXT = {'.tik', '.scr', '.shader', '.st', '.urc', '.cfg', '.txt', '.fxmap'}


def git(tree, *a):
    return subprocess.run(['git', '-C', tree, *a], capture_output=True, check=True).stdout.decode('utf-8', 'replace')


def digest(b, ext):
    return hashlib.sha1(b.replace(b'\r\n', b'\n') if ext in TEXT else b).hexdigest()


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--into', required=True)
    p.add_argument('--paks', action='append', required=True)
    p.add_argument('trees', nargs='+')
    a = p.parse_args(argv)
    packs = {}
    n = 0
    for d in a.paks:
        for f in glob.glob(os.path.join(d, '*.pk3')):
            n += 1
            z = zipfile.ZipFile(f)
            for m in z.namelist():
                packs.setdefault(m.lower(), []).append((z, m, os.path.basename(f)))
    if not n:
        print('no pak found: nothing was checked')
        return 2
    have = {f.lower() for f in git(a.into, 'ls-files', '-z').split('\0') if f}
    bad = 0
    for tree in a.trees:
        ign = [f for f in git(tree, 'ls-files', '-z', '--others', '--ignored', '--exclude-standard').split('\0') if f]
        same = seen = 0
        for f in ign:
            ext = os.path.splitext(f)[1].lower()
            if ext not in EXT or f.startswith(SKIP) or f.lower() in have:
                continue
            seen += 1
            hits = packs.get(f.lower())
            if not hits:
                print('MISSING', tree, f)
                bad += 1
                continue
            with open(os.path.join(tree, f), 'rb') as h:
                want = digest(h.read(), ext)
            if any(digest(z.read(m), ext) == want for z, m, _ in hits):
                same += 1
            else:
                print('OTHER', tree, f, 'in', ', '.join(q for _, _, q in hits))
                bad += 1
        print('%s: %d ignored files, %d of a kind that ships, %d of them in a pak with the same content' % (tree, len(ign), seen, same))
    print('IGNORED ASSETS:', 'FAIL, %d to look at' % bad if bad else 'PASS')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
