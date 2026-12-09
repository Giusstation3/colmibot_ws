import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'colmibot_camara'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Axalli',
    maintainer_email='xochitl.lopez@itam.mx',
    description='Camara de COLMIBOT: codigos de barras (R5), fotos (R3) y video en vivo (R6)',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'lector_codigos = colmibot_camara.lector_codigos:main',
            'fotos_ronda = colmibot_camara.fotos_ronda:main',
            'clips_ronda = colmibot_camara.clips_ronda:main',
            'imagen_prueba = colmibot_camara.imagen_prueba:main',
            'camara_opencv = colmibot_camara.camara_opencv:main',
            'decisiones = colmibot_camara.decisiones:main',
            'decisiones_vision = colmibot_camara.decisiones_vision:main',
        ],
    },
)
