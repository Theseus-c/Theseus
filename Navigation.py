import os
import sys
from typing import Dict, List, Tuple, Optional
from collections import defaultdict
import random
import asyncio

class bcolors:
    if sys.stdout.isatty():
        HEADER = '\033[95m'
        OKBLUE = '\033[94m'
        OKCYAN = '\033[96m'
        OKGREEN = '\033[92m'
        WARNING = '\033[93m'
        FAIL = '\033[91m'
        ENDC = '\033[0m'
        BOLD = '\033[1m'
        UNDERLINE = '\033[4m'
    else:
        HEADER = ''
        OKBLUE = ''
        OKCYAN = ''
        OKGREEN = ''
        WARNING = ''
        FAIL = ''
        ENDC = ''
        BOLD = ''
        UNDERLINE = ''

class Node:
    def __init__(self, action: str, resource: str, operation: str,
                 subtype: str, index: int, failed_count: int = 0):
        self.action = action
        self.resource = resource
        self.operation = operation
        self.subtype = subtype
        self.index = index
        self.failed_count = failed_count

    def __repr__(self):
        return f"Node({self.action}, {self.resource}, {self.operation}, {self.subtype}, index={self.index}, failed_count={self.failed_count})"

    def key4(self) -> Tuple[str, str, str, str]:
        return self.action, self.resource, self.operation, self.subtype

class Cluster:
    def __init__(self, resource: str, operation: str):
        self.resource = resource
        self.operation = operation
        self.nodes: List[Node] = []
        self.predecessors: List['Cluster'] = []
        self.successors: List['Cluster'] = []

    def is_empty(self) -> bool:
        return len(self.nodes) == 0

    def __repr__(self):
        return f"Cluster({self.resource}, {self.operation}, nodes={len(self.nodes)})"


class DependencyGraph:
    OPS = ('create', 'read', 'update', 'unknown', 'delete')

    def __init__(self, crawler):
        self.clusters: Dict[Tuple[str, str], Cluster] = {}
        self.parent_cache: Dict[str, List[str]] = defaultdict(list)
        self.resource_context_indices: Dict[str, Dict[str, List[int]]] = defaultdict(lambda: defaultdict(list))
        self.resource_aliases: Dict[str, str] = {}
        self.registered_edge_indices: set = set()
        self.crawler = crawler
        self.max_failed_count = 10

    def normalize_resource_name(self, resource: str) -> str:
        if not isinstance(resource, str):
            return "unknown"
        return resource.strip().lower().replace('-', ' ')

    def resolve_resource(self, resource: str) -> str:
        res = self.normalize_resource_name(resource)
        visited = set()
        while res in self.resource_aliases and res not in visited:
            visited.add(res)
            res = self.resource_aliases[res]
        return res

    def _ensure_placeholders(self, resource: str):
        resource = self.resolve_resource(resource)
        for op in self.OPS:
            key = (resource, op)
            if key not in self.clusters:
                self.clusters[key] = Cluster(resource, op)

        self.build_default_order_edges(resource)

    def add_node(self, node: Node):
        canonical_res = self.resolve_resource(node.resource)
        node.resource = canonical_res
        if node.operation not in self.OPS:
            node.operation = 'unknown'

        self._ensure_placeholders(canonical_res)
        if node.index >= 0:
            self.registered_edge_indices.add(node.index)
            if node.index not in self.resource_context_indices[canonical_res][node.operation]:
                self.resource_context_indices[canonical_res][node.operation].append(node.index)

        failed_count = node.failed_count
        if failed_count > self.max_failed_count:
            print(bcolors.OKGREEN + f"[Navigation] Node {node.key4()} failed too many times, skipping." + bcolors.ENDC)
            return False

        cluster = self.clusters[(canonical_res, node.operation)]
        cluster.nodes.append(node)

        return True

    def _all_nodes(self) -> List[Node]:
        out = []
        for c in self.clusters.values():
            out.extend(c.nodes)
        return out

    def get_managed_edge_indices(self) -> set:
        return set(self.registered_edge_indices)

    def has_active_nodes(self) -> bool:
        return any(not c.is_empty() for c in self.clusters.values())

    def has_external_pending_work(self) -> bool:
        if not self.crawler:
            return False
        req_q = getattr(self.crawler, "request_queue", None)
        ans_q = getattr(self.crawler, "analysis_queue", None)
        if req_q is not None and not req_q.empty():
            return True
        if ans_q is not None and not ans_q.empty():
            return True
        graph = getattr(self.crawler, "graph", None)
        if graph is None or not hasattr(graph, "edges"):
            return False
        managed = self.get_managed_edge_indices()
        for idx, edge in enumerate(graph.edges):
            if idx in managed:
                continue
            if not edge.visited and not edge.value.after_resource_operation and not edge.value.after_context:
                if not graph.is_blocking(edge):
                    return True
        return False

    def _can_reach(self, start: Cluster, target: Cluster) -> bool:
        if start == target:
            return True
        visited = {start}
        stack = [start]
        while stack:
            curr = stack.pop()
            for succ in curr.successors:
                if succ == target:
                    return True
                if succ not in visited:
                    visited.add(succ)
                    stack.append(succ)
        return False

    def _resource_has_pending_nodes(self, resource: str) -> bool:
        resource = self.resolve_resource(resource)
        for op in self.OPS:
            cluster = self.clusters.get((resource, op))
            if cluster is not None and not cluster.is_empty():
                return True
        return False

    def _sample_resource_context_indices(self, resource: str, max_samples: int = 3) -> List[int]:
        resource = self.resolve_resource(resource)
        op_map = self.resource_context_indices.get(resource, {})
        primary_pool = []
        for op in ('create', 'read'):
            primary_pool.extend(op_map.get(op, []))

        # Fallback to current cluster nodes if indices were not populated via add_node
        if not primary_pool:
            for op in ('create', 'read'):
                cluster = self.clusters.get((resource, op))
                if cluster:
                    primary_pool.extend(n.index for n in cluster.nodes if n.index >= 0)

        sampled = []
        if primary_pool:
            unique_primary = list(dict.fromkeys(primary_pool))
            sampled.extend(random.sample(unique_primary, min(max_samples, len(unique_primary))))

        if len(sampled) < max_samples:
            secondary_pool = []
            for op in ('update', 'unknown', 'delete'):
                secondary_pool.extend(op_map.get(op, []))
                cluster = self.clusters.get((resource, op))
                if cluster:
                    secondary_pool.extend(n.index for n in cluster.nodes if n.index >= 0)
            remaining = [idx for idx in dict.fromkeys(secondary_pool) if idx not in sampled]
            if remaining:
                need = max_samples - len(sampled)
                sampled.extend(random.sample(remaining, min(need, len(remaining))))

        return sampled

    def _has_cycle_and_get_path(self, src: Cluster, dst: Cluster) -> Tuple[bool, List[Cluster]]:
        if src == dst:
            return True, [src]

        visited = set()

        def dfs(current: Cluster, target: Cluster, trace: List[Cluster]) -> Optional[List[Cluster]]:
            if current == target:
                return trace + [current]
            visited.add(current)
            trace.append(current)
            for succ in current.successors:
                if succ not in visited:
                    found = dfs(succ, target, trace)
                    if found is not None:
                        return found
            trace.pop()
            return None

        path_dst_to_src = dfs(dst, src, [])
        if path_dst_to_src is not None:
            # path_dst_to_src is [dst, ..., src]; adding src -> dst closes the cycle
            return True, path_dst_to_src
        return False, []

    def _add_directed_edge(self, src: Cluster, dst: Cluster):
        if src == dst:
            return
        if dst not in src.successors:
            src.successors.append(dst)
        if src not in dst.predecessors:
            dst.predecessors.append(src)

    def _remove_directed_edge(self, src: Cluster, dst: Cluster) -> bool:
        removed = False
        if dst in src.successors:
            src.successors.remove(dst)
            removed = True
        if src in dst.predecessors:
            dst.predecessors.remove(src)
            removed = True
        return removed

    def _link_clusters(self, src: Cluster, dst: Cluster):
        has_cycle, cycle_path = self._has_cycle_and_get_path(src, dst)
        if has_cycle:
            print(bcolors.OKGREEN + "Found cycle (skipping synchronous edge): " + bcolors.ENDC)
            for c in cycle_path:
                print(bcolors.OKGREEN + f" - Cluster({c.resource}, {c.operation})" + bcolors.ENDC)
            return
        self._add_directed_edge(src, dst)

    def _mark_invalid_dependency_cache(self, parent_res: str, child_res: str):
        if not self.crawler:
            return
        rel_cache = getattr(self.crawler, "resource_parent_child_relationship", None)
        if isinstance(rel_cache, dict):
            rel_cache.setdefault(parent_res, {})[child_res] = False
        inv_cache = getattr(self.crawler, "resource_child_parent_relationship", None)
        if isinstance(inv_cache, dict) and child_res in inv_cache:
            inv_cache[child_res].pop(parent_res, None)

    def _is_node_already_done_or_exceeded(self, node: Node, canonical_res: str) -> Tuple[bool, int]:
        if not self.crawler or not hasattr(self.crawler, "graph"):
            return False, node.failed_count
        g = self.crawler.graph
        succ_table = getattr(g, "successful_resource_operations", {})
        fail_table = getattr(g, "failed_resource_operations", {})
        if (
            succ_table.get(canonical_res, {})
            .get(node.action, {})
            .get(node.subtype, {})
            .get(node.operation, 0)
            > 0
        ):
            return True, node.failed_count
        merged_fc = (
            fail_table.get(canonical_res, {})
            .get(node.action, {})
            .get(node.subtype, {})
            .get(node.operation, node.failed_count)
        )
        effective_fc = max(node.failed_count, merged_fc)
        if effective_fc > self.max_failed_count:
            return True, effective_fc
        return False, effective_fc

    def _mark_crawler_edge_visited(self, edge_index: int):
        if not self.crawler or not hasattr(self.crawler, "graph"):
            return
        g = self.crawler.graph
        edges = getattr(g, "edges", None)
        if isinstance(edges, list) and 0 <= edge_index < len(edges) and hasattr(g, "visit_edge"):
            if not edges[edge_index].visited:
                g.visit_edge(edges[edge_index])

    def _migrate_relationship_caches(self, other_res: str, canonical_res: str):
        if not self.crawler:
            return
        rel_cache = getattr(self.crawler, "resource_parent_child_relationship", None)
        if isinstance(rel_cache, dict):
            # 1. Migrate entries where other_res was the parent
            if other_res in rel_cache:
                other_children = rel_cache.pop(other_res)
                canon_children = rel_cache.setdefault(canonical_res, {})
                for c_res, val in other_children.items():
                    resolved_c = self.resolve_resource(c_res)
                    if resolved_c == canonical_res:
                        continue
                    if resolved_c not in canon_children:
                        canon_children[resolved_c] = val
                    elif val is True:
                        canon_children[resolved_c] = True

            # 2. Migrate entries where other_res was the child under any parent
            for p_res, children_dict in list(rel_cache.items()):
                if not isinstance(children_dict, dict) or other_res not in children_dict:
                    continue
                val = children_dict.pop(other_res)
                resolved_p = self.resolve_resource(p_res)
                if resolved_p == canonical_res:
                    continue
                if canonical_res not in children_dict:
                    children_dict[canonical_res] = val
                elif val is True:
                    children_dict[canonical_res] = True

            if canonical_res in rel_cache:
                rel_cache[canonical_res].pop(canonical_res, None)

        inv_cache = getattr(self.crawler, "resource_child_parent_relationship", None)
        if isinstance(inv_cache, dict):
            if other_res in inv_cache:
                other_parents = inv_cache.pop(other_res)
                canon_parents = inv_cache.setdefault(canonical_res, {})
                for p_res, val in other_parents.items():
                    resolved_p = self.resolve_resource(p_res)
                    if resolved_p != canonical_res and val:
                        canon_parents[resolved_p] = True
            for c_res, parents_dict in list(inv_cache.items()):
                if isinstance(parents_dict, dict) and other_res in parents_dict:
                    val = parents_dict.pop(other_res)
                    resolved_c = self.resolve_resource(c_res)
                    if resolved_c != canonical_res and val:
                        parents_dict[canonical_res] = True
            if canonical_res in inv_cache:
                inv_cache[canonical_res].pop(canonical_res, None)

    def _merge_resources(self, canonical_resource: str, resources_to_merge: List[str]):
        canonical_res = self.resolve_resource(canonical_resource)
        if not canonical_res or canonical_res == "unknown":
            canonical_res = self.resolve_resource(resources_to_merge[0])

        self._ensure_placeholders(canonical_res)
        merged_others = []
        for res in resources_to_merge:
            resolved = self.resolve_resource(res)
            if resolved and resolved != canonical_res and resolved not in merged_others:
                merged_others.append(resolved)

        if not merged_others:
            return canonical_res

        for other_res in merged_others:
            self.resource_aliases[other_res] = canonical_res

            # Synchronize crawler Graph's completed/failed resource operation sets if present
            if self.crawler and hasattr(self.crawler, "graph"):
                for attr_name in ("successful_resource_operations", "failed_resource_operations"):
                    op_table = getattr(self.crawler.graph, attr_name, None)
                    if isinstance(op_table, dict) and other_res in op_table:
                        other_methods = op_table.pop(other_res)
                        canon_methods = op_table.setdefault(canonical_res, {})
                        for m, ops_dict in other_methods.items():
                            canon_ops = canon_methods.setdefault(m, {})
                            for concrete_op, crud_dict in ops_dict.items():
                                canon_cruds = canon_ops.setdefault(concrete_op, {})
                                for crud_t, cnt in crud_dict.items():
                                    canon_cruds[crud_t] = canon_cruds.get(crud_t, 0) + cnt

            # Migrate cached parent-child relationships
            self._migrate_relationship_caches(other_res, canonical_res)

            # Merge historical context indices
            if other_res in self.resource_context_indices:
                for op, indices in self.resource_context_indices[other_res].items():
                    target_list = self.resource_context_indices[canonical_res][op]
                    for idx in indices:
                        if idx not in target_list:
                            target_list.append(idx)
                del self.resource_context_indices[other_res]

            # Collect external inter-resource neighbors before removing other_res clusters
            external_preds = []
            external_succs = []
            crawler_edges = getattr(getattr(self.crawler, "graph", None), "edges", None)
            for op in self.OPS:
                other_cluster = self.clusters.get((other_res, op))
                target_cluster = self.clusters[(canonical_res, op)]

                # Filter existing canonical nodes against newly merged completion/failure counts
                kept_target_nodes = []
                for existing_node in target_cluster.nodes:
                    existing_node.resource = canonical_res
                    skip_node, new_fc = self._is_node_already_done_or_exceeded(existing_node, canonical_res)
                    existing_node.failed_count = new_fc
                    if skip_node:
                        self._mark_crawler_edge_visited(existing_node.index)
                    else:
                        kept_target_nodes.append(existing_node)
                target_cluster.nodes = kept_target_nodes

                if other_cluster is None:
                    continue

                existing_indices = {n.index for n in target_cluster.nodes}
                for node in other_cluster.nodes:
                    node.resource = canonical_res
                    if isinstance(crawler_edges, list) and 0 <= node.index < len(crawler_edges):
                        before_ro = getattr(crawler_edges[node.index].value, "before_resource_operation", None)
                        if isinstance(before_ro, dict) and "resource" in before_ro:
                            before_ro["resource"] = canonical_res
                    skip_node, new_fc = self._is_node_already_done_or_exceeded(node, canonical_res)
                    node.failed_count = new_fc
                    if skip_node:
                        self._mark_crawler_edge_visited(node.index)
                    elif node.index not in existing_indices:
                        target_cluster.nodes.append(node)
                        existing_indices.add(node.index)

                for pred in list(other_cluster.predecessors):
                    self._remove_directed_edge(pred, other_cluster)
                    if pred.resource != other_res and pred.resource != canonical_res:
                        external_preds.append((pred, target_cluster))

                for succ in list(other_cluster.successors):
                    self._remove_directed_edge(other_cluster, succ)
                    if succ.resource != other_res and succ.resource != canonical_res:
                        external_succs.append((target_cluster, succ))

                other_cluster.nodes.clear()
                del self.clusters[(other_res, op)]

            # Re-attach external inter-resource edges if they preserve DAG property
            for pred, target_cluster in external_preds:
                if (pred.resource, pred.operation) in self.clusters:
                    has_cyc, _ = self._has_cycle_and_get_path(pred, target_cluster)
                    if not has_cyc:
                        self._add_directed_edge(pred, target_cluster)
            for target_cluster, succ in external_succs:
                if (succ.resource, succ.operation) in self.clusters:
                    has_cyc, _ = self._has_cycle_and_get_path(target_cluster, succ)
                    if not has_cyc:
                        self._add_directed_edge(target_cluster, succ)

        print(bcolors.OKGREEN + f"[Navigation] Merged resources {merged_others} into canonical resource '{canonical_res}'" + bcolors.ENDC)
        return canonical_res

    async def _link_inter_resource_clusters(self, src: Cluster, dst: Cluster):
        src_res = self.resolve_resource(src.resource)
        dst_res = self.resolve_resource(dst.resource)
        src_op = src.operation
        dst_op = dst.operation

        max_rounds = 5
        for _ in range(max_rounds):
            src_res = self.resolve_resource(src_res)
            dst_res = self.resolve_resource(dst_res)
            if src_res == dst_res:
                return
            src = self.clusters[(src_res, src_op)]
            dst = self.clusters[(dst_res, dst_op)]

            if dst in src.successors:
                return

            has_cycle, path_dst_to_src = self._has_cycle_and_get_path(src, dst)
            if not has_cycle:
                self._add_directed_edge(src, dst)
                return

            # Extract all inter-resource edges along path [dst, ..., src] plus candidate edge (src -> dst)
            full_chain = path_dst_to_src + [dst]
            cycle_edges: List[Tuple[str, str]] = []
            cycle_resources: List[str] = []
            for c in path_dst_to_src:
                if c.resource not in cycle_resources:
                    cycle_resources.append(c.resource)
            for i in range(len(full_chain) - 1):
                u, v = full_chain[i], full_chain[i + 1]
                if u.resource != v.resource and (u.resource, v.resource) not in cycle_edges:
                    cycle_edges.append((u.resource, v.resource))

            print(bcolors.OKGREEN + "Found inter-resource dependency cycle: " + str(cycle_edges) + bcolors.ENDC)

            resolution = {}
            if self.crawler and hasattr(self.crawler, "resolve_resource_cycle_async"):
                context_map = {
                    res: self._sample_resource_context_indices(res, max_samples=3)
                    for res in cycle_resources
                }
                resolution = await self.crawler.resolve_resource_cycle_async(
                    cycle_resources, cycle_edges, context_map
                )

            strategy = resolution.get("strategy") if isinstance(resolution, dict) else None
            made_progress = False

            if strategy == "merge":
                raw_to_merge = resolution.get("resources_to_merge", [])
                canonical = resolution.get("canonical_resource", "")
                valid_to_merge = [
                    self.resolve_resource(r)
                    for r in raw_to_merge
                    if isinstance(r, str) and self.resolve_resource(r) in cycle_resources
                ]
                valid_to_merge = list(dict.fromkeys(valid_to_merge))
                if len(valid_to_merge) >= 2:
                    if not isinstance(canonical, str) or not canonical.strip():
                        canonical = valid_to_merge[0]
                    before_count = len(self.clusters)
                    self._merge_resources(canonical, valid_to_merge)
                    if len(self.clusters) < before_count:
                        made_progress = True

            elif strategy == "break":
                invalid_edge = resolution.get("invalid_edge", {})
                if isinstance(invalid_edge, dict):
                    inv_child = self.resolve_resource(invalid_edge.get("child", ""))
                    inv_parent = self.resolve_resource(invalid_edge.get("parent", ""))
                    if (inv_child, inv_parent) in cycle_edges:
                        self._mark_invalid_dependency_cache(inv_parent, inv_child)
                        if (inv_child, inv_parent) == (src_res, dst_res):
                            print(bcolors.OKGREEN + f"[Navigation] Break cycle by skipping candidate edge: {src_res}.delete -> {dst_res}.delete" + bcolors.ENDC)
                            return
                        inv_src = self.clusters.get((inv_child, 'delete'))
                        inv_dst = self.clusters.get((inv_parent, 'delete'))
                        if inv_src and inv_dst and self._remove_directed_edge(inv_src, inv_dst):
                            print(bcolors.OKGREEN + f"[Navigation] Break cycle by removing edge: {inv_child}.delete -> {inv_parent}.delete" + bcolors.ENDC)
                            made_progress = True

            if not made_progress:
                break

        # Safe fallback: reject the cycle-forming candidate edge and cache as False so DAG invariant strictly holds
        src_res = self.resolve_resource(src_res)
        dst_res = self.resolve_resource(dst_res)
        if src_res != dst_res:
            self._mark_invalid_dependency_cache(dst_res, src_res)
            print(bcolors.OKGREEN + f"[Navigation] Fallback cycle break: rejected candidate edge {src_res}.delete -> {dst_res}.delete" + bcolors.ENDC)

    def build_default_order_edges(self, resource: str):
        order = list(self.OPS)
        for i in range(len(order) - 1):
            c1 = self.clusters[(resource, order[i])]
            c2 = self.clusters[(resource, order[i + 1])]
            self._link_clusters(c1, c2)

    async def has_predecessor_for_delete(self, cluster: Cluster):
        potential_parent_name = self.resolve_resource(cluster.resource)
        parent_cluster = self.clusters.get((potential_parent_name, 'delete'))
        if parent_cluster is None:
            return False

        rel_cache = getattr(self.crawler, "resource_parent_child_relationship", {}) if self.crawler else {}
        parent_cached = rel_cache.get(potential_parent_name, {}) if isinstance(rel_cache, dict) else {}

        uncached_children = []
        cached_true_to_link = []
        seen_children = set()

        for res_name, op in list(self.clusters.keys()):
            if op != 'delete':
                continue
            resolved_child = self.resolve_resource(res_name)
            if resolved_child == potential_parent_name or resolved_child in seen_children:
                continue
            seen_children.add(resolved_child)

            if not self._resource_has_pending_nodes(resolved_child):
                continue

            child_delete_cluster = self.clusters.get((resolved_child, 'delete'))
            if child_delete_cluster is not None and self._can_reach(child_delete_cluster, parent_cluster):
                # Transitive dependency child.delete -> ... -> parent.delete already exists
                continue

            if resolved_child in parent_cached:
                if parent_cached[resolved_child]:
                    cached_true_to_link.append(resolved_child)
                continue

            uncached_children.append(resolved_child)

        analysis_results = []
        for c_name in cached_true_to_link:
            analysis_results.append({'child_name': c_name, 'is_parent_child': True})

        if uncached_children:
            potential_parent_index_list = self._sample_resource_context_indices(potential_parent_name, max_samples=3)
            tasks_info = []
            for potential_child_name in uncached_children:
                potential_child_index_list = self._sample_resource_context_indices(potential_child_name, max_samples=3)
                tasks_info.append({
                    'parent_name': potential_parent_name,
                    'parent_indices': potential_parent_index_list,
                    'child_name': potential_child_name,
                    'child_indices': potential_child_index_list
                })

            semaphore = asyncio.Semaphore(int(os.getenv("IRD_CONCURRENCY", 50)))

            async def analyze_with_semaphore(task_info):
                async with semaphore:
                    is_parent_child = await self.crawler.infer_resource_dependency_relationship_async(
                        task_info['parent_name'],
                        task_info['parent_indices'],
                        task_info['child_name'],
                        task_info['child_indices']
                    )
                    return {
                        'child_name': task_info['child_name'],
                        'is_parent_child': is_parent_child
                    }

            fetched = await asyncio.gather(*[analyze_with_semaphore(info) for info in tasks_info])
            analysis_results.extend(fetched)

        for result in analysis_results:
            if result['is_parent_child']:
                curr_parent = self.resolve_resource(potential_parent_name)
                curr_child = self.resolve_resource(result['child_name'])
                if curr_parent != curr_child:
                    c_clust = self.clusters.get((curr_child, 'delete'))
                    p_clust = self.clusters.get((curr_parent, 'delete'))
                    if c_clust is not None and p_clust is not None and not self._can_reach(c_clust, p_clust):
                        await self._link_inter_resource_clusters(c_clust, p_clust)

        final_parent = self.resolve_resource(potential_parent_name)
        final_parent_cluster = self.clusters.get((final_parent, 'delete'))
        if final_parent_cluster is not None:
            return not self.is_all_predecessors_empty(final_parent_cluster, set())

        return False

    def is_all_predecessors_empty(self, cluster: Cluster, empty_clusters: set):
        if cluster in empty_clusters:
            return True
        for p in cluster.predecessors:
            if not p.is_empty():
                return False
            if not self.is_all_predecessors_empty(p, empty_clusters):
                return False
            else:
                empty_clusters.add(p)
        return True

class Scheduler:
    DEFAULT_OP_WEIGHTS = {
        'create': 100.0,
        'read': 80.0,
        'update': 60.0,
        'unknown': 40.0,
        'delete': 10.0,
    }

    def __init__(self, graph: DependencyGraph):
        self.graph = graph
        self.op_weights = {
            'create': float(os.getenv("SCHED_WEIGHT_CREATE", self.DEFAULT_OP_WEIGHTS['create'])),
            'read': float(os.getenv("SCHED_WEIGHT_READ", self.DEFAULT_OP_WEIGHTS['read'])),
            'update': float(os.getenv("SCHED_WEIGHT_UPDATE", self.DEFAULT_OP_WEIGHTS['update'])),
            'unknown': float(os.getenv("SCHED_WEIGHT_UNKNOWN", self.DEFAULT_OP_WEIGHTS['unknown'])),
            'delete': float(os.getenv("SCHED_WEIGHT_DELETE", self.DEFAULT_OP_WEIGHTS['delete'])),
        }

    def _eligible_clusters(self):
        candidates = []
        for c in self.graph.clusters.values():
            if self.graph.is_all_predecessors_empty(c, set()):
                candidates.append(c)
        return candidates

    def _pick_weighted_candidate(self, candidates: List[Cluster]) -> Cluster:
        weights = [max(self.op_weights.get(c.operation, 1.0), 1e-6) for c in candidates]
        return random.choices(candidates, weights=weights, k=1)[0]

    async def pick_and_run(self):
        candidates = [c for c in self._eligible_clusters() if not c.is_empty()]
        if not candidates:
            return -1

        has_in_graph_non_delete = any(c.operation != 'delete' for c in candidates)
        has_external_pending = self.graph.has_external_pending_work()
        cluster = None
        selected = False
        attempted = set()

        while candidates:
            cand = self._pick_weighted_candidate(candidates)
            candidates.remove(cand)
            resolved_key = (self.graph.resolve_resource(cand.resource), cand.operation)
            if resolved_key in attempted:
                continue
            attempted.add(resolved_key)

            cluster = self.graph.clusters.get(resolved_key)
            if cluster is None or cluster.is_empty():
                continue
            if not self.graph.is_all_predecessors_empty(cluster, set()):
                continue
            if cluster.operation == 'delete':
                # When only delete clusters remain in the graph while external (e.g., resource=="unknown")
                # work is still pending, yield with ~90% probability so unknown-resource edges run first.
                if not has_in_graph_non_delete and has_external_pending and random.randint(0, 100) <= 90:
                    return -1

                has_pred = await self.graph.has_predecessor_for_delete(cluster)
                resolved_key = (self.graph.resolve_resource(cluster.resource), 'delete')
                attempted.add(resolved_key)
                cluster = self.graph.clusters.get(resolved_key)
                if not has_pred and cluster is not None and not cluster.is_empty() and self.graph.is_all_predecessors_empty(cluster, set()):
                    selected = True
                    break
                # Graph structure may have changed (new edge or merged resource); add any newly eligible clusters
                for new_cand in self._eligible_clusters():
                    new_key = (self.graph.resolve_resource(new_cand.resource), new_cand.operation)
                    if not new_cand.is_empty() and new_key not in attempted and new_cand not in candidates:
                        candidates.append(new_cand)
                has_in_graph_non_delete = any(c.operation != 'delete' for c in candidates)
            else:
                selected = True
                break

        if not selected or cluster is None or cluster.is_empty():
            return -1

        nodes = sorted(cluster.nodes, key=lambda n: n.failed_count)
        min_fc = nodes[0].failed_count
        smallest = [n for n in nodes if n.failed_count == min_fc]
        node = random.choice(smallest)
        cluster.nodes.remove(node)
        return node.index

    def feedback(self, node: Node, succeed: bool):
        resolved_res = self.graph.resolve_resource(node.resource)
        node.resource = resolved_res
        op = node.operation if node.operation in self.graph.OPS else 'unknown'
        node.operation = op
        key = (resolved_res, op)
        if key not in self.graph.clusters:
            print(bcolors.OKGREEN + f"[Navigation] No cluster found for {key}, skipping feedback." + bcolors.ENDC)
            return
        same_cluster = self.graph.clusters[key]
        if succeed:
            same_cluster.nodes = [
                n for n in same_cluster.nodes if n.key4() != node.key4()
            ]
        else:
            for n in same_cluster.nodes:
                if n.key4() == node.key4():
                    n.failed_count += 1

            same_cluster.nodes = [
                n for n in same_cluster.nodes if n.failed_count <= self.graph.max_failed_count
            ]