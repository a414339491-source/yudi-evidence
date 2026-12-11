import json
from struct import unpack_from
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.btree_node import BTreeNode

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
tree = v.root_tree
root = tree.root
bs = disk.block_size

# btree_info from the tail of the root node block
raw_root = bytes(root.block)
info = c_apfs.btree_info(raw_root[len(raw_root) - len(c_apfs.btree_info):])
fx = info.bt_fixed
tail = {
    'bt_flags': int(fx.bt_flags), 'bt_node_size': int(fx.bt_node_size),
    'bt_key_size': int(fx.bt_key_size), 'bt_val_size': int(fx.bt_val_size),
    'bt_longest_key': int(info.bt_longest_key), 'bt_longest_val': int(info.bt_longest_val),
    'bt_key_count': int(info.bt_key_count), 'bt_node_count': int(info.bt_node_count),
}

root_oid = v.object.apfs_root_tree_oid
seen = set()
leaf_records = 0
flag_combos = {}
def walk(node, depth):
    global leaf_records
    block = int(node.address)
    if block in seen: raise ValueError(f'repeated block {block}')
    seen.add(block)
    combo = str(node.flags)
    flag_combos[combo] = flag_combos.get(combo, 0) + 1
    if depth == 0:
        leaf_records += node.nkeys
        return
    for idx in range(node.nkeys):
        vrec = tree._read_value(node, idx)
        rel = unpack_from('<Q', vrec)[0]
        child_block = v.omap.lookup(root_oid + rel, v.xid)
        child = BTreeNode.from_address(disk, child_block)
        walk(child, depth - 1)

walk(root, root.level)
print(json.dumps({
    'xid': v.xid, 'root_level': root.level,
    'tail_declared': tail,
    'reachable_nodes': len(seen),
    'leaf_records': leaf_records,
    'flag_combinations': flag_combos,
}, indent=2))
f.close()
