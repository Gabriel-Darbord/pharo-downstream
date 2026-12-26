"
I stand for a `PlantedShelf`. The planted change sends nothing new to one, so the tool must say nothing about me.

```smalltalk
PlantedShelfProxy new oldest
```
"
Class {
	#name : 'PlantedShelfProxy',
	#superclass : 'Object',
	#category : 'Planted-SilentUses',
	#package : 'Planted-SilentUses'
}

{ #category : 'accessing' }
PlantedShelfProxy >> hooks [

	^ #(  )
]

{ #category : 'accessing' }
PlantedShelfProxy >> oldest [

	^ 'stands for the oldest'
]

{ #category : 'initialization' }
PlantedShelfProxy >> restore [

	^ self
]
