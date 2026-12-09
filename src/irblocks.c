// Counts the defined functions, their basic blocks and the blocks ending in an invoke of LLVM bitcode files,
// one line per file: <file> <functions> <blocks> <invoke blocks>
#include <stdio.h>
typedef struct O *LLVMContextRef; typedef struct O2 *LLVMModuleRef; typedef struct O3 *LLVMMemoryBufferRef;
typedef struct O4 *LLVMValueRef; typedef struct O5 *LLVMBasicBlockRef;
LLVMContextRef LLVMContextCreate(void);
void LLVMContextDispose(LLVMContextRef);
int LLVMCreateMemoryBufferWithContentsOfFile(const char*, LLVMMemoryBufferRef*, char**);
int LLVMParseIRInContext(LLVMContextRef, LLVMMemoryBufferRef, LLVMModuleRef*, char**);
void LLVMDisposeModule(LLVMModuleRef);
LLVMValueRef LLVMGetFirstFunction(LLVMModuleRef);
LLVMValueRef LLVMGetNextFunction(LLVMValueRef);
int LLVMIsDeclaration(LLVMValueRef);
LLVMBasicBlockRef LLVMGetFirstBasicBlock(LLVMValueRef);
LLVMBasicBlockRef LLVMGetNextBasicBlock(LLVMBasicBlockRef);
LLVMValueRef LLVMGetBasicBlockTerminator(LLVMBasicBlockRef);
int LLVMGetInstructionOpcode(LLVMValueRef);
enum { LLVMInvoke = 5 }; // LLVMOpcode of llvm-c/Core.h

int main(int c, char **v){
  for (int i = 1; i < c; i++) {
    LLVMContextRef ctx = LLVMContextCreate();
    LLVMMemoryBufferRef buf; LLVMModuleRef mod; char *err = 0;
    if (LLVMCreateMemoryBufferWithContentsOfFile(v[i], &buf, &err)) { fprintf(stderr, "%s\n", err); return 1; }
    if (LLVMParseIRInContext(ctx, buf, &mod, &err)) { fprintf(stderr, "%s\n", err); return 1; }
    size_t blocks = 0, invokes = 0;
    for (LLVMValueRef f = LLVMGetFirstFunction(mod); f; f = LLVMGetNextFunction(f)) {
      if (LLVMIsDeclaration(f)) continue;
      for (LLVMBasicBlockRef b = LLVMGetFirstBasicBlock(f); b; b = LLVMGetNextBasicBlock(b)) {
        blocks++;
        LLVMValueRef terminator = LLVMGetBasicBlockTerminator(b);
        if (terminator && LLVMGetInstructionOpcode(terminator) == LLVMInvoke) invokes++;
      }
    }
    printf("%s %zu %zu\n", v[i], blocks, invokes);
    LLVMDisposeModule(mod);
    LLVMContextDispose(ctx);
  }
}
