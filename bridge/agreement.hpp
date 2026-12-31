// Use Windows CNG for P-256 agreement and its SHA-256 KDF.
struct Agreement {
    BCRYPT_ALG_HANDLE alg=nullptr;
    BCRYPT_KEY_HANDLE key=nullptr;
    struct Blob {BCRYPT_ECCKEY_BLOB header; BYTE xy[64];};
    Blob pub{};
    void reset(){
        if(key)BCryptDestroyKey(key);
        if(alg)BCryptCloseAlgorithmProvider(alg,0);
        key=nullptr;alg=nullptr;
    }
    ~Agreement(){reset();}
    bool create(){
        reset();ULONG n=0;
        return !BCryptOpenAlgorithmProvider(&alg,BCRYPT_ECDH_P256_ALGORITHM,nullptr,0)
            && !BCryptGenerateKeyPair(alg,&key,256,0)&&!BCryptFinalizeKeyPair(key,0)
            && !BCryptExportKey(key,nullptr,BCRYPT_ECCPUBLIC_BLOB,(BYTE*)&pub,sizeof(pub),&n,0)
            && n==sizeof(pub);
    }
    bool derive(const BYTE* xy,BYTE* result){
        Blob other=pub;
        memcpy(other.xy,xy,64);
        BCRYPT_KEY_HANDLE remote=nullptr;
        BCRYPT_SECRET_HANDLE secret=nullptr;
        ULONG n=0;
        WCHAR hash[]=BCRYPT_SHA256_ALGORITHM;
        BCryptBuffer item{sizeof(hash),KDF_HASH_ALGORITHM,hash};
        BCryptBufferDesc params{BCRYPTBUFFER_VERSION,1,&item};
        bool ok=!BCryptImportKeyPair(alg,nullptr,BCRYPT_ECCPUBLIC_BLOB,&remote,(BYTE*)&other,sizeof(other),0)
            && !BCryptSecretAgreement(key,remote,&secret,0)
            && !BCryptDeriveKey(secret,BCRYPT_KDF_HASH,&params,result,32,&n,0)&&n==32;
        if(secret)BCryptDestroySecret(secret);
        if(remote)BCryptDestroyKey(remote);
        return ok;
    }
};
