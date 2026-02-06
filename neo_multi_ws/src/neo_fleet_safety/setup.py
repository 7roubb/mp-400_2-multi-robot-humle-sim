from setuptools import find_packages, setup

package_name = 'neo_fleet_safety'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/fleet_safety.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='super',
    maintainer_email='super@todo.todo',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'yield_manager = neo_fleet_safety.yield_manager:main',
            'deadlock_breaker = neo_fleet_safety.deadlock_breaker:main',
            'multi_robot_awareness = neo_fleet_safety.multi_robot_awareness:main',
            'fleet_speed_limit = neo_fleet_safety.fleet_speed_limit:main',
        ],
    },
)
