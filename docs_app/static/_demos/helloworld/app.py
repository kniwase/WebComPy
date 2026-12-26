from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, h1


@define_component("hello-world-app")
def HelloWorld(_: ComponentContext[None]):
    return div[h1["Hello WebComPy!"]]


app = WebComPyApp(root_component=HelloWorld)
app.run()
