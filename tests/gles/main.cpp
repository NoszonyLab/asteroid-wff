// SPDX-License-Identifier: GPL-3.0-or-later
// qml(1) in a context of OpenGL ES, as on a watch: gles <major> <minor> <import path> <file> -- ...
// gles --dump <directory> writes the shaders that Qt itself uses for a ShaderEffect.
#include <QDirIterator>
#include <QFile>
#include <QGuiApplication>
#include <QOpenGLContext>
#include <QQmlApplicationEngine>
#include <QSurfaceFormat>
#include <QTextStream>

int main(int argc, char **argv)
{
    if (argc > 2 && !strcmp(argv[1], "--dump")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
        QGuiApplication app(argc, argv);
        QQmlApplicationEngine engine;
        engine.loadData("import QtQuick\nItem {}");
        QDirIterator it(":/qt-project.org/scenegraph", { "shadereffect*" }, QDir::Files, QDirIterator::Subdirectories);
        while (it.hasNext()) {
            QFile from(it.next());
            from.copy(QString(argv[2]) + '/' + it.fileName());
            QTextStream(stdout) << from.fileName() << '\n';
        }
        return 0;
    }
    if (argc < 5)
        return 2;
    QSurfaceFormat format;
    format.setRenderableType(QSurfaceFormat::OpenGLES);
    format.setVersion(atoi(argv[1]), atoi(argv[2]));
    format.setDepthBufferSize(24);
    format.setStencilBufferSize(8);
    QSurfaceFormat::setDefaultFormat(format);

    QGuiApplication app(argc, argv);
    QOpenGLContext context;
    if (!context.create() || !context.isOpenGLES()) {
        QTextStream(stderr) << "no OpenGL ES\n";
        return 3;
    }
    QTextStream(stdout) << "gles: " << context.format().majorVersion() << '.' << context.format().minorVersion() << Qt::endl;
    QQmlApplicationEngine engine;
    engine.addImportPath(argv[3]);
    QObject::connect(&engine, &QQmlApplicationEngine::objectCreationFailed, &app, [] { QCoreApplication::exit(4); }, Qt::QueuedConnection);
    engine.load(QUrl::fromLocalFile(argv[4]));
    return app.exec();
}
