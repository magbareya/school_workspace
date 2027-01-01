"""Which C# compiler errors correspond to an error of the simulator. The first error of the simulator must be one of the
errors that .NET reports, so that a student reads the right reason and not only "does not compile"."""
CODES = {k: set(v.split()) for k, v in {
    "divConst": "CS0020", "strayMember": "CS1597 CS1519", "overflowConst": "CS0220", "negConst": "CS0248", "constSize": "CS0150", "arraySize": "CS0847 CS0248", "ambiguousMath": "CS0121", "castConst": "CS0221", "notConst": "CS0133 CS0134 CS0623", "constCircle": "CS0110", "openComment": "CS1035", "arrayRank": "CS0623 CS0846 CS0847", "declAlone": "CS1023", "noAccess": "CS0122", "protectedVia": "CS1540", "noMember": "CS1061 CS0117 CS0103", "onlyDerived": "CS1061 CS0117", "needCast": "CS0266 CS1503", "needUnbox": "CS0266 CS1503",
    "cannotConvert": "CS0029 CS1503 CS0266", "doubleToInt": "CS0266 CS1503", "intToChar": "CS0266 CS1503 CS0029", "nullToValue": "CS0037 CS1503", "badCast": "CS0030 CS0039 CS0037", "asValue": "CS0077", "newAbstract": "CS0144",
    "mustOverride": "CS0534", "forgotOverride": "CS0534", "mustImplement": "CS0535", "interfaceAccess": "CS0737", "interfaceReturn": "CS0738", "nothingToOverride": "CS0115", "notVirtual": "CS0506", "overrideAccess": "CS0507", "overrideReturn": "CS0508",
    "abstractInConcrete": "CS0513", "abstractBody": "CS0500", "noBody": "CS0501", "privateVirtual": "CS0621", "circular": "CS0146 CS0516 CS0768", "duplicateClass": "CS0101 CS0528", "duplicateField": "CS0102", "duplicateMethod": "CS0111",
    "nameOfClass": "CS0542", "thisStatic": "CS0026 CS1511 CS0027", "needObject": "CS0120 CS0236", "viaClass": "CS0120", "staticViaObject": "CS0176", "ctorName": "CS1520", "unknownType": "CS0246 CS1547 CS0670", "baseFirst": "CS1722", "twoBases": "CS1721",
    "badBase": "CS0509 CS0713", "noDefaultCtor": "CS7036", "baseCtor": "CS7036", "ctorArgs": "CS1729", "argCount": "CS1501 CS7036", "argType": "CS1503 CS1502", "ambiguous": "CS0121", "baseAbstract": "CS0205", "lessOpen": "CS0050 CS0051 CS0052 CS0060",
    "interfaceBody": "CS8701 CS0531", "fieldInInterface": "CS0525", "notAllPaths": "CS0161", "unassigned": "CS0165", "badTarget": "CS0131", "thisReadOnly": "CS1604", "constAssign": "CS0131", "lengthReadOnly": "CS0200", "badOp1": "CS0023", "badOp2": "CS0019",
    "condBool": "CS0029", "notMethod": "CS1955 CS0149", "needParens": "CS0428 CS0019 CS1503 CS0119", "typeAsValue": "CS0119", "returnInVoid": "CS0127", "staticType": "CS0712 CS0723", "inStaticClass": "CS0708 CS0710", "staticVirtual": "CS0112", "modifiers": "CS0113 CS0503", "twoWords": "CS0107 CS1004", "loneBrace": "CS8086", "declInStep": "CS1525 CS1002 CS1026 CS1513", "tooEarly": "CS0841 CS0844", "staticBase": "CS0709", "constObject": "CS0134", "badModifier": "CS0106 CS0504 CS0681 CS1527 CS0418 CS0501 CS1530",
    "interfaceBase": "CS0527", "hidesAbstract": "CS0533", "unknownName": "CS0103", "unknownMethod": "CS0103", "needClassName": "CS0103", "duplicate": "CS0128 CS0136", "badIndexing": "CS0021", "voidValue": "CS1503 CS0019 CS8121 CS0029 CS0815", "returnNeedsValue": "CS0126", "badIs": "CS8121 CS0019"}.items()}


def right_reason(engine_code, compiler_text):
    """True when the simulator gives a reason that .NET gives too (codes that are not in the list are not compared)."""
    return engine_code not in CODES or any(c in compiler_text for c in CODES[engine_code])


EXCEPTIONS = {"argument": "ArgumentException", "argumentNull": "ArgumentNullException", "arrayRange": "IndexOutOfRangeException", "stringRange": "IndexOutOfRangeException", "arrayStore": "ArrayTypeMismatchException",
    "divZero": "DivideByZeroException", "format": "FormatException", "invalidCast": "InvalidCastException", "negativeSize": "OverflowException", "overflow": "OverflowException", "nullRef": "NullReferenceException",
    "randomRange": "ArgumentOutOfRangeException", "startRange": "ArgumentOutOfRangeException", "repeatRange": "ArgumentOutOfRangeException", "roundDigits": "ArgumentOutOfRangeException", "substringRange": "ArgumentOutOfRangeException", "stackOverflow": "StackOverflowException", "tooLong": "Timeout", "typeInit": "TypeInitializationException", "tooBig": "OutOfMemoryException"}


def same_end(real, mine):
    """The program runs in both, and ends in the same way: without an error, or with the same exception."""
    return mine["kind"] != "compile" and (EXCEPTIONS.get(mine["code"]) if mine["kind"] else "") == real["error"]


def agree(real, mine):
    """The simulator does the same as .NET: the same compile error, or the same output and the same exception."""
    if real["compile"]:
        return mine["kind"] == "compile" and right_reason(mine["code"], real["compile"])
    if real["error"] in ("StackOverflowException", "Timeout"):  # what was printed until then is lost
        return same_end(real, mine)
    return same_end(real, mine) and mine["out"] == real["out"]
