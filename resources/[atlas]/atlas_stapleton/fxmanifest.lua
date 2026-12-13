fx_version 'cerulean'
game 'gta5'

author 'Project Atlas Worktree 03 (atlas-stapleton)'
description 'NYCHA Stapleton Houses reconciled residential blocks, open-air galleries, MLOs & grounds'
version '1.0.0'

this_is_a_map 'yes'

files {
    'stream/*.ymf',
    'stream/*.ytd',
    'stream/*.ydr',
    'stream/*.ybn',
    'stream/*.ytyp',
    'stream/*.ymap',
}

data_file 'DLC_ITYP_REQUEST' 'stream/atst_stapleton.ytyp'
data_file 'OX_DOORLOCK_CONFIG' 'data/atst_doorlocks.lua'
