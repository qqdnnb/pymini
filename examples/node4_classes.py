"""节点 4 示例：类、继承、属性、装饰器、闭包。"""


class Animal:
    def __init__(self, name):
        self.name = name

    def speak(self):
        return self.name + " 叫了一声"

    def __repr__(self):
        return "Animal(" + self.name + ")"


class Dog(Animal):
    def speak(self):
        return super().speak() + "：汪"


class Cat(Animal):
    def speak(self):
        return super().speak() + "：喵"


for animal in [Dog("阿黄"), Cat("咪咪")]:
    print(animal.speak())

print(Dog("阿黄"))


class Counter:
    def __init__(self):
        self.n = 0

    def __call__(self, step=1):
        self.n += step
        return self.n

    def __len__(self):
        return self.n


counter = Counter()
counter()
counter(5)
print("计数", counter.n, "长度", len(counter))


def logged(fn):
    def wrapper(*args):
        print("调用参数个数", len(args))
        return fn(*args)
    return wrapper


@logged
def add(a, b):
    return a + b


print("结果", add(2, 3))


def make_adder(n):
    def add_n(x):
        return x + n
    return add_n


add10 = make_adder(10)
print(add10(7))


class Window:
    def __enter__(self):
        print("打开窗口")
        return self

    def __exit__(self, exc_type, exc, tb):
        print("关闭窗口")
        return False


with Window():
    print("窗口里干活")
