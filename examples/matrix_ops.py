"""二维列表：矩阵乘法与转置。"""


def make_matrix(rows, cols):
    return [[0] * cols for _ in range(rows)]


def matmul(a, b):
    n = len(a)
    m = len(b)
    p = len(b[0])
    out = make_matrix(n, p)
    for i in range(n):
        for j in range(p):
            total = 0
            for k in range(m):
                total += a[i][k] * b[k][j]
            out[i][j] = total
    return out


a = [[1, 2], [3, 4]]
b = [[5, 6], [7, 8]]
c = matmul(a, b)
print(c)
for row in c:
    print(row, sum(row))


def transpose(matrix):
    return [[row[i] for i in range(len(matrix))] for row in matrix]


print(transpose(a))
print([[value * 2 for value in row] for row in a])
print(make_matrix(2, 3))
