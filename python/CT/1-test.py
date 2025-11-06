# 查看iobjectspy包的内容
import iobjectspy
print(dir(iobjectspy))

# 查看包的文件结构
import os
iobjectspy_path = os.path.dirname(iobjectspy.__file__)
print("iobjectspy包路径:", iobjectspy_path)

# 列出文件
for file in os.listdir(iobjectspy_path):
    print(file)