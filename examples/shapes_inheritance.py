"""类、继承、多态与自定义异常。"""


class Shape:
    def __init__(self, name):
        self.name = name

    def area(self):
        raise NotImplementedError("子类必须实现 area")

    def __repr__(self):
        return f"{self.name}(面积={self.area():.2f})"


class Rectangle(Shape):
    def __init__(self, width, height):
        super().__init__("长方形")
        self.width = width
        self.height = height

    def area(self):
        return self.width * self.height


class Circle(Shape):
    def __init__(self, radius):
        super().__init__("圆")
        self.radius = radius

    def area(self):
        return 3.14159 * self.radius * self.radius


shapes = [Rectangle(3, 4), Circle(2), Rectangle(1, 5)]
for shape in shapes:
    print(shape)
print(sum(shape.area() for shape in shapes) > 20)
print(isinstance(shapes[1], Shape), isinstance(shapes[0], Circle))

try:
    Shape("未知").area()
except NotImplementedError as err:
    print("基类方法报错：", err)
