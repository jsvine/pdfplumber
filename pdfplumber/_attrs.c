#define PY_SSIZE_T_CLEAN
#include <Python.h>

/* Only exact builtins can bypass resolve_all. Subclasses can carry PDF
 * references or implement their own iteration and construction semantics. */
static int is_scalar(PyObject *value)
{
    return value == Py_None || PyBool_Check(value) || PyLong_CheckExact(value) ||
           PyFloat_CheckExact(value) || PyUnicode_CheckExact(value) ||
           PyBytes_CheckExact(value);
}

static PyObject *resolve_value(PyObject *value, PyObject *resolve)
{
    if (is_scalar(value)) {
        Py_INCREF(value);
        return value;
    }
    if (PyTuple_CheckExact(value)) {
        Py_ssize_t size = PyTuple_GET_SIZE(value);
        for (Py_ssize_t i = 0; i < size; ++i) {
            if (!is_scalar(PyTuple_GET_ITEM(value, i))) {
                return PyObject_CallFunctionObjArgs(resolve, value, NULL);
            }
        }
        /* resolve_all constructs a new tuple even for a flat sequence. */
        PyObject *copy = PyTuple_New(size);
        if (copy == NULL) {
            return NULL;
        }
        for (Py_ssize_t i = 0; i < size; ++i) {
            PyObject *item = PyTuple_GET_ITEM(value, i);
            Py_INCREF(item);
            PyTuple_SET_ITEM(copy, i, item);
        }
        return copy;
    }
    return PyObject_CallFunctionObjArgs(resolve, value, NULL);
}

static PyObject *collect(PyObject *self, PyObject *args)
{
    PyObject *fields, *allowed, *resolve;
    if (!PyArg_ParseTuple(args, "OOO:collect", &fields, &allowed, &resolve)) {
        return NULL;
    }
    if (!PyDict_CheckExact(fields)) {
        PyErr_SetString(PyExc_TypeError, "fields must be a dict");
        return NULL;
    }

    /* Keep Python's live items iterator and its mutation checks across
     * callbacks into resolve_all. Each pair owns both borrowed references. */
    PyObject *items = PyObject_CallMethod(fields, "items", NULL);
    if (items == NULL) {
        return NULL;
    }
    PyObject *iterator = PyObject_GetIter(items);
    Py_DECREF(items);
    if (iterator == NULL) {
        return NULL;
    }
    PyObject *result = PyDict_New();
    if (result == NULL) {
        Py_DECREF(iterator);
        return NULL;
    }

    PyObject *pair;
    while ((pair = PyIter_Next(iterator)) != NULL) {
        PyObject *key = PyTuple_GET_ITEM(pair, 0);
        int keep = PySequence_Contains(allowed, key);
        if (keep < 0) {
            Py_DECREF(pair);
            break;
        }
        if (keep) {
            PyObject *value = resolve_value(PyTuple_GET_ITEM(pair, 1), resolve);
            if (value == NULL) {
                Py_DECREF(pair);
                break;
            }
            int status = PyDict_SetItem(result, key, value);
            Py_DECREF(value);
            if (status < 0) {
                Py_DECREF(pair);
                break;
            }
        }
        Py_DECREF(pair);
    }
    Py_DECREF(iterator);
    if (PyErr_Occurred()) {
        Py_DECREF(result);
        return NULL;
    }
    return result;
}

static PyMethodDef methods[] = {
    {"collect", collect, METH_VARARGS, "Filter and resolve PDF object attributes."},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_attrs", NULL, -1, methods
};

PyMODINIT_FUNC PyInit__attrs(void)
{
    return PyModule_Create(&module);
}
