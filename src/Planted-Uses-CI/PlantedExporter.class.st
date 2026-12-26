"
No group of the baseline loads my package, so only my source says what I use.

```smalltalk
PlantedExporter new export
```
"
Class {
	#name : 'PlantedExporter',
	#superclass : 'Object',
	#category : 'Planted-Uses-CI',
	#package : 'Planted-Uses-CI'
}

{ #category : 'accessing' }
PlantedExporter >> export [

	^ PlantedArchive new oldest
]
