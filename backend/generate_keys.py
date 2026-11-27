from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend

# Generate private key
key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048,
    backend=default_backend()
)

# Convert private key to PEM format
private_pem = key.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption()
)

# Get public key and convert to PEM format
public_pem = key.public_key().public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo
)

# Write keys to files
with open('config_keys/jwt_rs256_private.pem', 'wb') as f:
    f.write(private_pem)

with open('config_keys/jwt_rs256_public.pem', 'wb') as f:
    f.write(public_pem)

print('RSA256 key pair generated successfully!')
print('Private key: config_keys/jwt_rs256_private.pem')
print('Public key: config_keys/jwt_rs256_public.pem')
