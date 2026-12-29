/* view.h - what the C++ files of the app share */
#pragma once
#include "qt_min.h"
#include "unit.h"
#include "graph30.h"
#include "chip.h"

inline void *operator new(unsigned int, void *p) { return p; }

extern const QMetaObject *const qobject_meta_import __asm__("__imp_?staticMetaObject@QObject@@2UQMetaObject@@B");

/* shell.cpp */
class ViewShell;
ViewShell *shell_start(QQuickView *view);            /* before the QML is loaded */
void shell_qml_loaded(ViewShell *shell);             /* after it */
