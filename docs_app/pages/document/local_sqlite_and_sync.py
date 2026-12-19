from webcompy.components import ComponentContext, define_component
from webcompy.router import RouterContext
from webcompy.template import load_markdown_document

from ...components.docs_page import docs_page_template


@define_component()
async def LocalSqliteAndSyncPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/local_sqlite_and_sync.md", copyable_code_blocks=True, heading_anchors=True
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(doc, context.props.path)
