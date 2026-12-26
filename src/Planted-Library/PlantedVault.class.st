"
I am a part of the planted library, which stands for Pharo when the tool is tested. I work with archives, and with what stands for one. After the planted change I send `#prepare` to them.

```smalltalk
PlantedVault new keep: PlantedArchive new
```
"
Class {
	#name : 'PlantedVault',
	#superclass : 'Object',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'adding' }
PlantedVault >> keep: anArchive [

	^ anArchive printed
]
