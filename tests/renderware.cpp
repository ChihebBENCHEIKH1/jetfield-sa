#include <rw.h>
#include <cstdio>
#include <cstdlib>

int main(int argc, char **argv)
{
    if (argc != 5 || !rw::Engine::init()) return 1;
    rw::registerMeshPlugin();
    rw::registerNativeDataPlugin();
    rw::registerAtomicRightsPlugin();
    rw::registerMaterialRightsPlugin();
    rw::registerHAnimPlugin();
    rw::registerMatFXPlugin();
    if (!rw::Engine::open(nullptr) || !rw::Engine::start()) return 2;

    rw::StreamFile texFile;
    if (!texFile.open(argv[2], "rb") ||
        !rw::findChunk(&texFile, rw::ID_TEXDICTIONARY, nullptr, nullptr)) return 3;
    auto *dictionary = rw::TexDictionary::streamRead(&texFile);
    texFile.close();
    if (!dictionary || dictionary->count() != 1 || !dictionary->find(argv[3])) return 4;
    rw::TexDictionary::setCurrent(dictionary);

    rw::StreamFile modelFile;
    if (!modelFile.open(argv[1], "rb") ||
        !rw::findChunk(&modelFile, rw::ID_CLUMP, nullptr, nullptr)) return 5;
    auto *clump = rw::Clump::streamRead(&modelFile);
    modelFile.close();
    if (!clump || clump->countAtomics() != std::atoi(argv[4])) return 6;
    auto *expected = dictionary->find(argv[3]);
    int triangles = 0;
    for (auto *link = clump->atomics.link.next; link != clump->atomics.end(); link = link->next) {
        auto *geometry = rw::Atomic::fromClump(link)->geometry;
        if (!geometry || geometry->matList.numMaterials != 1 ||
            geometry->matList.materials[0]->texture != expected) return 7;
        triangles += geometry->numTriangles;
    }

    std::printf("%s: %d meshes, %d triangles, verified matching TXD reference\n",
                argv[3], clump->countAtomics(), triangles);
    clump->destroy();
    dictionary->destroy();
    rw::Engine::stop();
    rw::Engine::close();
    rw::Engine::term();
}
