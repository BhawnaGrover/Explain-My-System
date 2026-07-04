from __future__ import annotations

from backend.domain.entities.graph import GraphEdge, GraphNode
from backend.domain.entities.parsed_code import ParsedFile
from backend.domain.value_objects.graph_relationship import GraphNodeType, GraphRelationshipType


class KnowledgeGraphBuilder:
    """Build repository knowledge graph nodes and edges from parsed files."""

    def build(self, repository_id: str, parsed_files: list[ParsedFile]) -> tuple[list[GraphNode], list[GraphEdge]]:
        nodes: list[GraphNode] = []
        edges: list[GraphEdge] = []
        seen_nodes: set[str] = set()

        repo_node_id = f"repo:{repository_id}"
        nodes.append(
            GraphNode(
                id=repo_node_id,
                node_type=GraphNodeType.REPOSITORY,
                name=repository_id,
                repository_id=repository_id,
            )
        )
        seen_nodes.add(repo_node_id)

        for pf in parsed_files:
            file_id = f"file:{repository_id}:{pf.file}"
            if file_id not in seen_nodes:
                nodes.append(
                    GraphNode(
                        id=file_id,
                        node_type=GraphNodeType.FILE,
                        name=pf.file,
                        repository_id=repository_id,
                        file_path=pf.file,
                    )
                )
                seen_nodes.add(file_id)
                edges.append(
                    GraphEdge(
                        source_id=repo_node_id,
                        target_id=file_id,
                        relationship=GraphRelationshipType.DEPENDS_ON,
                        repository_id=repository_id,
                    )
                )

            for imp in pf.imports:
                import_id = f"import:{repository_id}:{pf.file}:{imp.module}"
                if import_id not in seen_nodes:
                    nodes.append(
                        GraphNode(
                            id=import_id,
                            node_type=GraphNodeType.EXTERNAL_SERVICE,
                            name=imp.module,
                            repository_id=repository_id,
                            file_path=pf.file,
                        )
                    )
                    seen_nodes.add(import_id)
                edges.append(
                    GraphEdge(
                        source_id=file_id,
                        target_id=import_id,
                        relationship=GraphRelationshipType.IMPORTS,
                        repository_id=repository_id,
                    )
                )

            for cls in pf.classes:
                class_id = f"class:{repository_id}:{pf.file}:{cls.name}"
                if class_id not in seen_nodes:
                    nodes.append(
                        GraphNode(
                            id=class_id,
                            node_type=GraphNodeType.CLASS,
                            name=cls.name,
                            repository_id=repository_id,
                            file_path=pf.file,
                        )
                    )
                    seen_nodes.add(class_id)
                edges.append(
                    GraphEdge(
                        source_id=file_id,
                        target_id=class_id,
                        relationship=GraphRelationshipType.DEPENDS_ON,
                        repository_id=repository_id,
                    )
                )
                for base in cls.base_classes:
                    base_id = f"class:{repository_id}:{pf.file}:{base}"
                    edges.append(
                        GraphEdge(
                            source_id=class_id,
                            target_id=base_id,
                            relationship=GraphRelationshipType.INHERITS,
                            repository_id=repository_id,
                        )
                    )

            for func in pf.functions:
                func_id = f"func:{repository_id}:{pf.file}:{func.name}"
                if func_id not in seen_nodes:
                    nodes.append(
                        GraphNode(
                            id=func_id,
                            node_type=GraphNodeType.FUNCTION,
                            name=func.name,
                            repository_id=repository_id,
                            file_path=pf.file,
                            metadata={"async": str(func.is_async)},
                        )
                    )
                    seen_nodes.add(func_id)
                parent_id = (
                    f"class:{repository_id}:{pf.file}:{func.parent_class}"
                    if func.parent_class
                    else file_id
                )
                edges.append(
                    GraphEdge(
                        source_id=parent_id,
                        target_id=func_id,
                        relationship=GraphRelationshipType.DEPENDS_ON,
                        repository_id=repository_id,
                    )
                )
                for call in func.calls:
                    call_id = f"call:{repository_id}:{call}"
                    edges.append(
                        GraphEdge(
                            source_id=func_id,
                            target_id=call_id,
                            relationship=GraphRelationshipType.CALLS,
                            repository_id=repository_id,
                        )
                    )

            for api in pf.apis:
                api_id = f"api:{repository_id}:{pf.file}:{api.method}:{api.path}"
                if api_id not in seen_nodes:
                    nodes.append(
                        GraphNode(
                            id=api_id,
                            node_type=GraphNodeType.API,
                            name=f"{api.method} {api.path}",
                            repository_id=repository_id,
                            file_path=pf.file,
                            metadata={"framework": api.framework or ""},
                        )
                    )
                    seen_nodes.add(api_id)
                edges.append(
                    GraphEdge(
                        source_id=file_id,
                        target_id=api_id,
                        relationship=GraphRelationshipType.USES,
                        repository_id=repository_id,
                    )
                )

            for db in pf.database_calls:
                db_id = f"db:{repository_id}:{db.engine}:{db.operation}"
                if db_id not in seen_nodes:
                    nodes.append(
                        GraphNode(
                            id=db_id,
                            node_type=GraphNodeType.DATABASE,
                            name=db.engine or "database",
                            repository_id=repository_id,
                            file_path=pf.file,
                        )
                    )
                    seen_nodes.add(db_id)
                edges.append(
                    GraphEdge(
                        source_id=file_id,
                        target_id=db_id,
                        relationship=GraphRelationshipType.QUERIES,
                        repository_id=repository_id,
                    )
                )

        return nodes, edges
