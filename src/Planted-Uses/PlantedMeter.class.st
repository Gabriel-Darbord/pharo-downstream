"
The planted change removes the pool that I read, and the trait that I use.

```smalltalk
PlantedMeter new meter
```
"
Class {
	#name : 'PlantedMeter',
	#superclass : 'Object',
	#traits : 'TPlantedSorted',
	#classTraits : 'TPlantedSorted classTrait',
	#pools : [
		'PlantedUnits'
	],
	#category : 'Planted-Uses',
	#package : 'Planted-Uses'
}

{ #category : 'accessing' }
PlantedMeter >> meter [

	^ Meter
]
