from setuptools import find_packages, setup

package_name = 'colmibot_puente'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch',
            ['launch/ronda_sim.launch.py', 'launch/ronda_real.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='parallels',
    maintainer_email='giuseppevalencia28@gmail.com',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'puente_esp32 = colmibot_puente.puente_esp32:main',
            'arbitro = colmibot_puente.arbitro:main',
            'grabar_ruta = colmibot_puente.grabar_ruta:main',
            'seguir_ruta = colmibot_puente.seguir_ruta:main',
            'odometria_giro = colmibot_puente.odometria_giro:main',
        ],
    },
)
