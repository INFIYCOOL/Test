// Termux builds LLVM and the SPIR-V translator against a newer libc++ than NDK
// r29 ships, one that exports std::__hash_memory. NDK r29 hashes inline with the
// function below, so this definition matches the rest of the program.
#include <functional>

_LIBCPP_BEGIN_NAMESPACE_STD
size_t __hash_memory(const void* p, size_t n) noexcept {
  return __murmur2_or_cityhash<size_t>()(p, n);
}
_LIBCPP_END_NAMESPACE_STD
