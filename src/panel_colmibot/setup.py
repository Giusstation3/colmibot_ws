from setuptools import find_packages, setup

package_name = 'panel_colmibot'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/web', ['web/index.html']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='JuanPa',
    maintainer_email='juanpa@example.com',
    description='Panel web de COLMIBOT',
    license='TODO',
    entry_points={
        'console_scripts': ['panel = panel_colmibot.panel:main'],
    },
)
