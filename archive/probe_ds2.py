from dissect.apfs import APFS
with open('/root/work-sys/141-22145-021.dmg', 'rb') as f:
    a = APFS(f)
    v, = a.volumes
    ino = v.inode(29)
    for xf_key, xf_val in ino.xfields.items():
        print('key', getattr(xf_key, 'name', xf_key), 'valtype', type(xf_val).__name__)
        if type(xf_val).__name__ == 'j_dstream':
            print('dir:', [n for n in dir(xf_val) if not n.startswith('_')])
            try:
                print('repr:', xf_val)
            except Exception as e:
                print('repr err', e)
    print('PROBE2_DONE')
