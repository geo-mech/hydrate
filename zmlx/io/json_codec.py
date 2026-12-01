"""对象与 JSON 的互转：带类型注册的纯数据编解码。

JSON 原生只认 ``dict`` / ``list`` / ``str`` / ``int`` / ``float`` / ``bool`` /
``None``。自定义类型需要先通过 :meth:`JsonCodec.add_type` 登记；编码时会在
数据里平铺一个 ``"__type__"`` 标记，解码时据此还原成对象。

本模块只负责"对象 ↔ 纯 Python 结构"的编解码，文件的读写交给
:mod:`zmlx.io.json_ex`::

    from zmlx.io import json_ex
    from zmlx.io.json_codec import JsonCodec

    codec = JsonCodec()
    codec.add_type(MyType)                      # 类上实现了 to_dict / from_dict
    codec.add_type(Other,                       # 或显式指定编解码函数
                   encode=Other.get_data,
                   decode=Other.from_data)

    json_ex.write('run.json', codec.encode(obj))
    obj = codec.decode(json_ex.read('run.json'))

主要组件:
    JsonCodec — 带类型注册的对象 ↔ 纯数据编解码器

Note:
    - ``to_dict`` 可以直接返回嵌套的已登记对象（以及含它们的 list / dict），
      encode 会递归编码、decode 会递归还原后再交给 ``from_dict``；
      「自己把 children 拍平成纯 dict」的写法同样不受影响 —— 纯数据会原样
      递归，不会凭空多出类型标记。
    - 登记优先于原生类型 / 容器判断：``int`` / ``dict`` / ``list`` 等的
      **子类**可以登记（例如 ``IntEnum``）；``bool`` / ``int`` / ``float`` /
      ``str`` / ``list`` / ``tuple`` / ``dict`` 本身是 JSON 原生类型，
      不能登记。
    - ``tuple`` 由构造函数默认登记（JSON 没有 tuple）：编码为
      ``{"__type__": "tuple", "items": [...]}``，解码还原成 ``tuple``；
      嵌套 tuple 同样还原，``namedtuple`` 等子类按普通 ``tuple`` 处理
      （要保留类型请单独登记）。⚠️ 每条 tuple 都多一层包装，文件会更大；
      不需要保真时请在 ``to_dict`` 里自己转成 ``list``。
    - 其他非 JSON 内建类型（``set`` / ``frozenset`` / ``bytes`` / ``complex`` /
      ``range`` 等）默认不支持，需要时自己 ``add_type`` 登记；``list`` /
      ``dict`` 与原生标量本身已能无损往返，不需要（也不能）登记。
    - 注册的 ``encode`` 必须返回 dict；dict 的值可以是 JSON 纯数据，也可以是
      其他已登记对象（递归编码）。``dict`` 的键必须是 ``str`` —— JSON 对象
      本来就是字符串键，本模块不做隐式 ``str()`` 转换（那会把 ``{1: ...}``、
      对象键、tuple 键静默改写，甚至因转换后重名而丢键）。
    - ``"__type__"`` 在所有层级都是保留字：``encode`` 遇到任何普通 dict 里有
      它都会抛 ``ValueError``，它只由本模块自己生成。
    - 不含 ``"__type__"`` 的普通 JSON 读出来仍是 dict / list，保持兼容。
    - ``encode`` 的输出只含 dict / list 和 JSON 原生标量：未登记的标量子类
      （如 ``IntEnum``、``numpy.float64``）会被归一化成原生 ``int`` / ``float``
      / ``str``；``numpy`` 的 ``int64`` / ``float32`` / ``ndarray`` 不是标量
      子类，不在支持范围内，请先转成 Python 原生类型。

作者: 张召彬
"""

from typing import Any, Callable, Dict, Optional

__all__ = ['JsonCodec']


class JsonCodec:
    """带类型注册的对象 ↔ 纯 Python 数据编解码器。

    ``list`` / ``dict`` 与 JSON 标量自动处理；``tuple`` 默认按已登记类型
    编码（JSON 没有 tuple，见模块 ``Note``）。自定义类型需先调用
    :meth:`add_type` 登记"对象 → dict"与"dict → 对象"两个函数。

    与文件读写解耦：:meth:`encode` 得到可直接交给 ``json.dump`` /
    ``zmlx.io.json_ex`` 的结构，:meth:`decode` 接收 ``json.load`` 的结果::

        codec = JsonCodec()
        codec.add_type(MyType)                       # MyType.to_dict / from_dict
        codec.add_type(Other, encode=Other.get_data, decode=Other.from_data)
        json_ex.write('run.json', codec.encode(obj))   # 存
        obj = codec.decode(json_ex.read('run.json'))   # 读

    ``to_dict`` 的返回值里可以直接放其他已登记对象（也可以放在 list / dict
    里），:meth:`encode` / :meth:`decode` 会递归处理。

    Attributes:
        _types: 类型名 -> ``{cls, encode, decode}``。
        _by_cls: 类 -> 类型名，编码时按 MRO 查找。
    """

    def __init__(self) -> None:
        """创建编解码器；``tuple`` 默认已登记（见模块 ``Note``）。"""
        self._types: Dict[str, dict] = {}
        self._by_cls: Dict[type, str] = {}
        self.add_type(tuple, encode=self._encode_tuple,
                      decode=self._decode_tuple, name='tuple')

    def __repr__(self) -> str:
        return f"JsonCodec(types={sorted(self._types)})"

    def add_type(
        self,
        the_type: type,
        *,
        encode: Optional[Callable[[Any], dict]] = None,
        decode: Optional[Callable[[dict], Any]] = None,
        name: Optional[str] = None,
    ) -> type:
        """登记一个支持 JSON 编解码的类型。

        Args:
            the_type: 目标类。
            encode: 对象 -> 纯 dict 的函数；缺省时取 ``the_type.to_dict``。
                返回的 dict 里可以嵌其他已登记对象，编码时会递归处理；
                dict 的键必须是 ``str``，且不能含保留键 ``"__type__"``。
            decode: dict -> 新对象的函数；缺省时取 ``the_type.from_dict``
                （类方法或静态方法均可）；收到的 payload 里已登记对象
                已被递归还原。
            name: 写入数据的类型名；缺省为类名。

        Returns:
            ``the_type`` 本身，便于当装饰器使用（``@codec.add_type``）。

        Raises:
            TypeError: ``the_type`` 不是类；``name`` 不是非空字符串；
                ``the_type`` 是 JSON 原生类型（bool/int/float/str/list/dict）；
                或 ``encode`` / ``decode`` 既未传入、类上也没有对应方法。
            ValueError: 类型名或类型本身已登记（``tuple`` 由构造函数预登记，
                不能重复登记）。
        """
        if not isinstance(the_type, type):
            raise TypeError(f"the_type must be a class, but got {the_type!r}")
        if the_type in (bool, int, float, str, list, dict):
            raise TypeError(
                f"{the_type.__name__} is JSON-native and handled directly; "
                f"register a subclass instead"
            )
        if name is None:
            name = the_type.__name__
        if not isinstance(name, str) or not name:
            raise TypeError(f"name must be a non-empty str, but got {name!r}")
        name = str(name)   # str 子类归一化成原生 str
        if the_type in self._by_cls:
            raise ValueError(
                f"{the_type!r} already registered as {self._by_cls[the_type]!r}"
            )
        if name in self._types:
            raise ValueError(
                f"type name {name!r} already registered by {self._types[name]['cls']!r}"
            )
        if encode is None:
            encode = getattr(the_type, "to_dict", None)
        if decode is None:
            decode = getattr(the_type, "from_dict", None)
        if not callable(encode) or not callable(decode):
            raise TypeError(
                f"{the_type.__name__} needs to_dict/from_dict: define them on "
                f"the class or pass encode=/decode= to add_type()"
            )
        self._types[name] = dict(cls=the_type, encode=encode, decode=decode)
        self._by_cls[the_type] = name
        return the_type

    @staticmethod
    def _encode_tuple(obj: tuple) -> dict:
        """把 ``tuple`` 编码成 ``{'items': [...]}``（元素由 codec 递归编码）。

        Created by DeepSeek, 2026-11-28.
        """
        return {'items': list(obj)}

    @staticmethod
    def _decode_tuple(data: dict) -> tuple:
        """把 ``{'items': [...]}`` 还原成 ``tuple``。

        Created by DeepSeek, 2026-11-28.
        """
        items = data.get('items')
        if not isinstance(items, (list, tuple)):
            raise ValueError(
                f"tuple payload must contain a list at 'items', "
                f"but got {type(items).__name__}"
            )
        return tuple(items)

    def encode(self, obj: Any) -> Any:
        """把对象编码成 JSON 兼容的纯 Python 结构。

        已登记对象的 ``encode`` 返回 dict 后，会继续递归编码其中的内容
        （所以 ``to_dict`` 里可以直接放其他已登记对象）。

        Args:
            obj: 待编码对象。

        Returns:
            只由 dict / list 和 JSON 原生标量（bool / int / float / str /
            None）组成，可直接交给 ``json.dump`` 等写出；标量子类会被归一化。

        Raises:
            TypeError: 遇到未登记的类型；注册的 ``encode`` 返回值不是 dict；
                dict 的键不是 ``str``。
            ValueError: 任何普通 dict 里出现保留键 ``"__type__"``。
        """
        return self._encode(obj, path="$")

    def _encode(self, obj: Any, *, path: str) -> Any:
        """``encode`` 的递归实现（``path`` 只用于错误定位）。

        Created by DeepSeek, 2026-11-28.
        """
        if obj is None:
            return obj
        # 原生标量走快路径；它们的子类（IntEnum、np.float64 等）先查注册表
        if type(obj) in (bool, int, float, str):
            return obj
        # 登记优先：int / dict / list 的子类也在这里命中
        for klass in type(obj).__mro__:
            name = self._by_cls.get(klass)
            if name is not None:
                data = self._types[name]["encode"](obj)
                if not isinstance(data, dict):
                    raise TypeError(
                        f"encode({path}) must return a dict, "
                        f"but got {type(data).__name__}"
                    )
                return {"__type__": name, **self._encode(data, path=path)}
        if isinstance(obj, bool):
            return obj
        if isinstance(obj, int):
            return int(obj)      # 未登记的 int 子类（如 IntEnum）归一化
        if isinstance(obj, float):
            return float(obj)    # 如 numpy.float64
        if isinstance(obj, str):
            return str(obj)
        if isinstance(obj, (list, tuple)):
            result = []
            for i, value in enumerate(obj):
                if value is None or type(value) in (bool, int, float, str):
                    result.append(value)
                else:
                    result.append(self._encode(value, path=f"{path}[{i}]"))
            return result
        if isinstance(obj, dict):
            if "__type__" in obj:
                raise ValueError(f'encode({path}) must not contain "__type__"')
            result = {}
            for key, value in obj.items():
                if not isinstance(key, str):
                    raise TypeError(
                        f"dict key {key!r} at {path} must be str "
                        f"(JSON object keys are str)"
                    )
                if type(key) is not str:
                    key = str(key)   # str 子类归一化
                if value is None or type(value) in (bool, int, float, str):
                    result[key] = value
                else:
                    result[key] = self._encode(value, path=f"{path}[{key!r}]")
            return result
        raise TypeError(
            f"unsupported type {type(obj).__module__}.{type(obj).__qualname__} "
            f"at {path}; call add_type() first"
        )

    def decode(self, data: Any) -> Any:
        """把 ``json.load`` 得到的纯数据解码成对象。

        dict / list 容器会递归处理；已登记对象的 payload 也会先递归解码，
        再交给它的 ``decode``（所以 ``to_dict`` 里嵌的对象能自动还原）。

        Args:
            data: 来自 ``json.load`` / ``zmlx.io.json_ex.read`` 的结构。

        Returns:
            还原后的对象；不带 ``__type__`` 的 dict / list 会递归重建为等价结构。

        Raises:
            ValueError: ``__type__`` 不是字符串，或数据里的类型名未登记。
        """
        if isinstance(data, dict):
            if "__type__" in data:
                name = data["__type__"]
                if not isinstance(name, str) or name not in self._types:
                    raise ValueError(
                        f"unknown type {name!r}; registered: {sorted(self._types)}"
                    )
                info = self._types[name]
                payload = {
                    k: self.decode(v) for k, v in data.items() if k != "__type__"
                }
                return info["decode"](payload)
            return {k: self.decode(v) for k, v in data.items()}
        if isinstance(data, list):
            return [self.decode(v) for v in data]
        return data
