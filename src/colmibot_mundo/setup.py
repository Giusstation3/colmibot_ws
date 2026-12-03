from glob import glob

from setuptools import find_packages, setup

package_name = 'colmibot_mundo'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/worlds', glob('worlds/*.sdf')),
        ('share/' + package_name + '/textures', glob('textures/*.png')),
        ('share/' + package_name + '/audio',
            glob('audio/*.wav') + glob('audio/*.json')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='JuanPaCano-829',
    maintainer_email='juanpa2_canorub@outlook.com',
    description='Mundo de Gazebo de la planta de COLMIBOT',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [],
    },
)
