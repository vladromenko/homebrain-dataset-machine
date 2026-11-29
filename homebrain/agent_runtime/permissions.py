"""One model pool, distinct bounded tool authority for each role."""
ROLE_TOOLS = {
    'coordinator': {'status', 'receipt', 'delegate', 'operation', 'project'},
    'dataset': {'receipt', 'search', 'read', 'project'},
    'hardware': {'status', 'search', 'read', 'vision'},
    'code': {'search', 'read', 'git', 'check', 'status'},
    'learning': {'status', 'receipt', 'search', 'read', 'git', 'project'},
    'knowledge': {'search', 'read', 'memory', 'status'},
}
